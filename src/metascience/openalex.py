"""Download works from OpenAlex and turn them into a flat table.

OpenAlex (https://openalex.org) is a free, open index of scholarly works.
Requests without an API key share a small daily budget per IP address; a free
personal key gives each user their own budget. Pass it as ``api_key=`` or set
the ``OPENALEX_API_KEY`` environment variable.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import requests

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
    "n_authors",
    "n_authors_orcid",
    "has_funder",
    "cited_by_count",
)


class OpenAlexError(RuntimeError):
    """Raised when OpenAlex keeps failing or answers with an error."""


class OpenAlexClient:
    """Small OpenAlex client with cursor paging, retries and a disk cache.

    Parameters
    ----------
    api_key:
        OpenAlex API key. Defaults to the ``OPENALEX_API_KEY`` environment variable.
    cache_dir:
        Folder where raw pages are stored as JSON. ``None`` turns caching off.
    max_retries:
        Attempts per page for timeouts, 429 and 5xx answers.
    session:
        Optional :class:`requests.Session` (useful in tests).
    """

    def __init__(
        self,
        api_key: str | None = None,
        cache_dir: str | Path | None = ".metascience_cache",
        max_retries: int = 5,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENALEX_API_KEY")
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self.max_retries = max_retries
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", "metascience-python")

    # -- low level ---------------------------------------------------------

    def _cache_path(self, endpoint: str, params: dict[str, Any]) -> Path | None:
        if self.cache_dir is None:
            return None
        key = json.dumps([endpoint, sorted(params.items())], default=str)
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
        return self.cache_dir / f"{digest}.json"

    def get(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        """GET one page. The API key is never written to the cache key."""
        cache_path = self._cache_path(endpoint, params)
        if cache_path is not None and cache_path.exists():
            return json.loads(cache_path.read_text(encoding="utf-8"))

        query = dict(params)
        if self.api_key:
            query["api_key"] = self.api_key

        url = f"{API_URL}/{endpoint.lstrip('/')}"
        last_error: str = ""
        for attempt in range(self.max_retries):
            try:
                response = self.session.get(url, params=query, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = str(exc)
            else:
                if response.status_code == 200:
                    data = response.json()
                    if cache_path is not None:
                        cache_path.parent.mkdir(parents=True, exist_ok=True)
                        cache_path.write_text(json.dumps(data), encoding="utf-8")
                    return data
                last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                if response.status_code not in (429, 500, 502, 503, 504):
                    break
            time.sleep(min(2**attempt, 30))
        raise OpenAlexError(f"OpenAlex request failed ({url}): {last_error}")

    def iter_works(
        self, filters: dict[str, Any], per_page: int = 200, max_works: int | None = None
    ) -> Iterator[dict[str, Any]]:
        """Yield raw work records matching ``filters`` using cursor paging."""
        params: dict[str, Any] = {
            "filter": build_filter(filters),
            "select": ",".join(SELECT_FIELDS),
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


def fetch_works(
    ror: str | list[str] | None = None,
    years: int | tuple[int, int] | None = None,
    *,
    types: str | list[str] | None = None,
    filters: dict[str, Any] | None = None,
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
    max_works:
        Stop after this many works (handy for quick looks).

    Returns
    -------
    pandas.DataFrame
        One row per work, with the columns in :data:`COLUMNS`.
    """
    all_filters: dict[str, Any] = {}
    if ror is not None:
        rors = [ror] if isinstance(ror, str) else list(ror)
        all_filters["authorships.institutions.ror"] = [normalize_ror(r) for r in rors]
    if years is not None:
        all_filters["publication_year"] = years
    if types is not None:
        all_filters["type"] = [types] if isinstance(types, str) else list(types)
    if filters:
        all_filters.update(filters)
    if not all_filters:
        raise ValueError("Give at least one of ror, years, types or filters.")

    client = client or OpenAlexClient()
    return works_to_frame(client.iter_works(all_filters, max_works=max_works))


def works_to_frame(works: Any) -> pd.DataFrame:
    """Flatten raw OpenAlex work records into a :class:`pandas.DataFrame`."""
    rows = [_flatten(w) for w in works]
    frame = pd.DataFrame(rows, columns=list(COLUMNS))
    if not frame.empty:
        frame = frame.drop_duplicates("openalex_id").reset_index(drop=True)
    return frame.astype(
        {
            "year": "Int64",
            "is_oa": "boolean",
            "is_retracted": "boolean",
            "has_funder": "boolean",
            "n_authors": "Int64",
            "n_authors_orcid": "Int64",
            "cited_by_count": "Int64",
        }
    )


def _flatten(work: dict[str, Any]) -> dict[str, Any]:
    oa = work.get("open_access") or {}
    best = work.get("best_oa_location") or {}
    primary = work.get("primary_location") or {}
    source = (primary.get("source") or {}).get("display_name")
    authorships = work.get("authorships") or []
    doi = work.get("doi")
    if doi:
        doi = doi.removeprefix("https://doi.org/").lower()
    return {
        "openalex_id": (work.get("id") or "").removeprefix("https://openalex.org/") or None,
        "doi": doi,
        "title": work.get("title"),
        "year": work.get("publication_year"),
        "type": work.get("type"),
        "language": work.get("language"),
        "source": source,
        "is_oa": oa.get("is_oa"),
        "oa_status": oa.get("oa_status") or "unknown",
        "license": best.get("license"),
        "is_retracted": work.get("is_retracted"),
        "n_authors": len(authorships),
        "n_authors_orcid": sum(1 for a in authorships if (a.get("author") or {}).get("orcid")),
        "has_funder": bool(work.get("funders")),
        "cited_by_count": work.get("cited_by_count"),
    }
