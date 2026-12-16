"""Download works from OpenAlex and turn them into a flat table.

OpenAlex (https://openalex.org) is a free, open index of scholarly works.
Requests without an API key share a small daily budget per IP address; a free
personal key gives each user their own budget. Pass it as ``api_key=`` or set
the ``OPENALEX_API_KEY`` environment variable.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from ._http import APIError, JSONClient, normalize_doi
from .provenance import stamp

API_URL = "https://api.openalex.org"

#: Fields requested from OpenAlex. Keeping the list short makes pages smaller.
SELECT_FIELDS = (
    "id",
    "doi",
    "title",
    "publication_year",
    "type",
    "language",
    "open_access",
    "best_oa_location",
    "primary_location",
    "is_retracted",
    "is_paratext",
    "authorships",
    "funders",
    "cited_by_count",
)

#: Columns of the table returned by :func:`works_to_frame`, in order.
COLUMNS = (
    "openalex_id",
    "doi",
    "title",
    "year",
    "type",
    "language",
    "source",
    "is_oa",
    "oa_status",
    "license",
    "is_retracted",
    "is_paratext",
    "n_authors",
    "n_authors_orcid",
    "has_funder",
    "cited_by_count",
)


class OpenAlexError(APIError):
    """Raised when OpenAlex keeps failing or answers with an error."""


class OpenAlexClient(JSONClient):
    """OpenAlex client with cursor paging, retries and a disk cache.

    Parameters
    ----------
    api_key:
        OpenAlex API key. Defaults to the ``OPENALEX_API_KEY`` environment
        variable. It is sent with each request but never cached.
    cache_dir, max_age, max_retries, timeout, session:
        See :class:`metascience._http.JSONClient`.
    """

    base_url = API_URL
    error_class = OpenAlexError

    def __init__(
        self,
        api_key: str | None = None,
        cache_dir: str | Path | None = ".metascience_cache",
        max_age: float | None = None,
        max_retries: int = 5,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        super().__init__(cache_dir, max_age, max_retries, timeout, session)
        self.api_key = api_key if api_key is not None else os.environ.get("OPENALEX_API_KEY")
        #: ``meta`` block of the last page read (includes the total ``count``).
        self.last_meta: dict[str, Any] = {}

    def get(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        """GET one OpenAlex page."""
        data = self.get_json(endpoint, params, private_params={"api_key": self.api_key})
        assert data is not None
        self.last_meta = data.get("meta", {}) or {}
        return data

    def iter_works(
        self,
        filters: dict[str, Any],
        per_page: int = 200,
        max_works: int | None = None,
        select: Iterable[str] = SELECT_FIELDS,
    ) -> Iterator[dict[str, Any]]:
        """Yield raw work records matching ``filters`` using cursor paging."""
        params: dict[str, Any] = {
            "filter": build_filter(filters),
            "select": ",".join(select),
            "per-page": per_page,
            "cursor": "*",
        }
        yielded = 0
        while True:
            page = self.get("works", params)
            results = page.get("results", [])
            for work in results:
                yield work
                yielded += 1
                if max_works is not None and yielded >= max_works:
                    return
            cursor = page.get("meta", {}).get("next_cursor")
            if not results or not cursor:
                return
            params = {**params, "cursor": cursor}

    def group_counts(self, filters: dict[str, Any], group_by: str) -> pd.Series:
        """Count works matching ``filters`` per value of ``group_by``, in one request."""
        page = self.get("works", {"filter": build_filter(filters), "group_by": group_by})
        groups = page.get("group_by", []) or []
        counts = pd.Series(
            {str(g.get("key_display_name") or g.get("key")): int(g["count"]) for g in groups},
            dtype="int64",
        )
        counts.attrs["total"] = page.get("meta", {}).get("count")
        return counts


# -- helpers ---------------------------------------------------------------


def build_filter(filters: dict[str, Any]) -> str:
    """Turn ``{"publication_year": (2020, 2024), "type": "article"}`` into an
    OpenAlex filter string: ``publication_year:2020-2024,type:article``.

    Tuples of two values become ranges; lists become OR (``a|b``).
    """
    parts = []
    for key, value in filters.items():
        if value is None:
            continue
        if isinstance(value, tuple) and len(value) == 2:
            value = f"{value[0]}-{value[1]}"
        elif isinstance(value, (list, set)):
            value = "|".join(str(v) for v in value)
        elif isinstance(value, bool):
            value = str(value).lower()
        parts.append(f"{key}:{value}")
    return ",".join(parts)


def normalize_ror(ror: str) -> str:
    """Accept ``03xxxxx12`` or ``https://ror.org/03xxxxx12`` and return the full URL."""
    ror = ror.strip().rstrip("/")
    if ror.startswith("http"):
        return ror
    return f"https://ror.org/{ror.removeprefix('ror.org/')}"


def make_filters(
    ror: str | list[str] | None = None,
    years: int | tuple[int, int] | None = None,
    types: str | list[str] | None = None,
    filters: dict[str, Any] | None = None,
    exclude_paratext: bool = True,
) -> dict[str, Any]:
    """Build the OpenAlex filter dictionary used by every query of this package."""
    out: dict[str, Any] = {}
    if ror is not None:
        rors = [ror] if isinstance(ror, str) else list(ror)
        out["authorships.institutions.ror"] = [normalize_ror(r) for r in rors]
    if years is not None:
        out["publication_year"] = tuple(years) if isinstance(years, list) else years
    if types is not None:
        out["type"] = [types] if isinstance(types, str) else list(types)
    if filters:
        out.update(filters)
    if not out:
        raise ValueError("Give at least one of ror, years, types or filters.")
    if exclude_paratext:
        out.setdefault("is_paratext", False)
    return out


def fetch_works(
    ror: str | list[str] | None = None,
    years: int | tuple[int, int] | None = None,
    *,
    types: str | list[str] | None = None,
    filters: dict[str, Any] | None = None,
    exclude_paratext: bool = True,
    include_references: bool = False,
    max_works: int | None = None,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Download works from OpenAlex and return them as a flat table.

    Parameters
    ----------
    ror:
        ROR id(s) of the institution(s), e.g. ``"03xxxxx12"``.
    years:
        A single year or an inclusive ``(start, end)`` range.
    types:
        OpenAlex work type(s), e.g. ``"article"``.
    filters:
        Any extra OpenAlex filters, e.g. ``{"authorships.author.id": "A123"}``.
    exclude_paratext:
        Leave out paratext (covers, tables of contents, front matter), which
        would otherwise distort the indicators. On by default.
    include_references:
        Add a ``referenced_works`` column (list of OpenAlex ids), needed by
        :func:`metascience.cited_retracted`. Makes downloads larger.
    max_works:
        Stop after this many works (handy for quick looks).

    Returns
    -------
    pandas.DataFrame
        One row per work, with the columns in :data:`COLUMNS`. ``df.attrs``
        records how the table was made (see :func:`metascience.provenance`).
    """
    all_filters = make_filters(ror, years, types, filters, exclude_paratext)
    client = client or OpenAlexClient()
    select = SELECT_FIELDS + (("referenced_works",) if include_references else ())
    works = works_to_frame(
        client.iter_works(all_filters, max_works=max_works, select=select),
        include_references=include_references,
    )
    return stamp(
        works,
        source="OpenAlex",
        query={"filter": build_filter(all_filters), "max_works": max_works},
        retrieved=client.last_retrieved,
        total_results=client.last_meta.get("count"),
    )


def count_works(
    group_by: str,
    ror: str | list[str] | None = None,
    years: int | tuple[int, int] | None = None,
    *,
    types: str | list[str] | None = None,
    filters: dict[str, Any] | None = None,
    exclude_paratext: bool = True,
    client: OpenAlexClient | None = None,
) -> pd.Series:
    """Count works per value of any OpenAlex field without downloading them.

    One request, whatever the number of works. For example
    ``count_works("open_access.oa_status", ror=..., years=2024)``.
    """
    all_filters = make_filters(ror, years, types, filters, exclude_paratext)
    client = client or OpenAlexClient()
    counts = client.group_counts(all_filters, group_by)
    total = counts.attrs.get("total")
    return stamp(
        counts,
        source="OpenAlex",
        query={"filter": build_filter(all_filters), "group_by": group_by},
        retrieved=client.last_retrieved,
        total_results=total,
    )


def works_to_frame(
    works: Iterable[dict[str, Any]], include_references: bool = False
) -> pd.DataFrame:
    """Flatten raw OpenAlex work records into a :class:`pandas.DataFrame`."""
    rows = [_flatten(w, include_references) for w in works]
    columns = list(COLUMNS) + (["referenced_works"] if include_references else [])
    frame = pd.DataFrame(rows, columns=columns)
    if not frame.empty:
        frame = frame.drop_duplicates("openalex_id").reset_index(drop=True)
    return frame.astype(
        {
            "year": "Int64",
            "is_oa": "boolean",
            "is_retracted": "boolean",
            "is_paratext": "boolean",
            "has_funder": "boolean",
            "n_authors": "Int64",
            "n_authors_orcid": "Int64",
            "cited_by_count": "Int64",
        }
    )


def short_id(openalex_id: str | None) -> str | None:
    """``https://openalex.org/W123`` -> ``W123``."""
    if not openalex_id:
        return None
    return openalex_id.removeprefix("https://openalex.org/")


def _flatten(work: dict[str, Any], include_references: bool = False) -> dict[str, Any]:
    oa = work.get("open_access") or {}
    best = work.get("best_oa_location") or {}
    primary = work.get("primary_location") or {}
    source = (primary.get("source") or {}).get("display_name")
    authorships = work.get("authorships") or []
    row = {
        "openalex_id": short_id(work.get("id")),
        "doi": normalize_doi(work.get("doi")),
        "title": work.get("title"),
        "year": work.get("publication_year"),
        "type": work.get("type"),
        "language": work.get("language"),
        "source": source,
        "is_oa": oa.get("is_oa"),
        "oa_status": oa.get("oa_status") or "unknown",
        "license": best.get("license"),
        "is_retracted": work.get("is_retracted"),
        "is_paratext": work.get("is_paratext"),
        "n_authors": len(authorships),
        "n_authors_orcid": sum(1 for a in authorships if (a.get("author") or {}).get("orcid")),
        "has_funder": bool(work.get("funders")),
        "cited_by_count": work.get("cited_by_count"),
    }
    if include_references:
        row["referenced_works"] = [short_id(r) for r in work.get("referenced_works") or []]
    return row
