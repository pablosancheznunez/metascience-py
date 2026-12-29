"""Download works from OpenAlex and turn them into a flat table.

OpenAlex (https://openalex.org) is a free, open index of scholarly works.
Requests without an API key share a small daily budget per IP address; a free
personal key gives each user their own budget. Pass it as ``api_key=`` or set
the ``OPENALEX_API_KEY`` environment variable.
"""

from __future__ import annotations

import os
import warnings
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd
import requests

from ._http import APIError, JSONClient, normalize_doi
from .provenance import stamp

API_URL = "https://api.openalex.org"

#: Most results OpenAlex returns with basic (page-number) paging, used without a key.
MAX_BASIC_PAGING = 10_000

#: OpenAlex leaves retracted ("pulled") works out of lists and counts unless asked for them.
WITH_RETRACTED = {"include_pulled": "true"}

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
    "fwci",
    "citation_normalized_percentile",
    "apc_list",
    "apc_paid",
    "has_ai_disclosure",
    "study_designs",
    "sustainable_development_goals",
    "primary_topic",
    "keywords",
    "countries_distinct_count",
    "institutions_distinct_count",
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
    "fwci",
    "citation_percentile",
    "top_10_percent",
    "top_1_percent",
    "apc_list_usd",
    "apc_paid_usd",
    "has_ai_disclosure",
    "study_designs",
    "sdgs",
    "topic",
    "subfield",
    "field",
    "domain",
    "n_countries",
    "n_institutions",
    "source_id",
    "source_in_doaj",
    "source_is_core",
    "source_suspected_hijacked",
    "author_ids",
    "institution_ids",
    "countries",
    "max_affiliations_per_author",
    "author_names",
    "keywords",
)


class OpenAlexError(APIError):
    """Raised when OpenAlex keeps failing or answers with an error."""


class OpenAlexClient(JSONClient):
    """OpenAlex client with cursor paging, retries and a cache.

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
        cache_dir: str | Path | None = "memory",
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
        try:
            data = self.get_json(endpoint, params, private_params={"api_key": self.api_key})
        except OpenAlexError as exc:
            if "HTTP 401" in str(exc) or "HTTP 403" in str(exc):
                raise OpenAlexError(
                    "OpenAlex refused the request because it needs an API key (or the key "
                    "is not valid). Get a free key at https://openalex.org/settings/api and "
                    "pass api_key=... or set OPENALEX_API_KEY. Details: " + str(exc)[:300]
                ) from exc
            if "HTTP 429" in str(exc) and "temporarily" not in str(exc):  # not just busy
                raise OpenAlexError(self._spent_budget()) from exc
            raise
        assert data is not None
        self.last_meta = data.get("meta", {}) or {}
        return data

    def _spent_budget(self) -> str:
        """Say why OpenAlex refused a request and how to go on."""
        parts = ["OpenAlex refused the request (HTTP 429)."]
        if self.api_key:
            parts.append("The daily budget of your key is spent.")
        else:
            parts.append(
                "The free daily budget, shared by everyone on your network, is spent. Get a "
                "free key at https://openalex.org/settings/api and pass api_key=... or set "
                "OPENALEX_API_KEY."
            )
        if self.cache_dir is not None:
            parts.append("The answers already received are kept: run it again and it goes on "
                         "from there.")
        elif self.in_memory:
            parts.append("The answers already received are kept until Python closes; to keep "
                         "them longer, pass cache_dir=\"folder\".")
        parts.append("Files exported from Web of Science, Scopus, Dimensions or Lens can be "
                     "read without OpenAlex, with read_export().")
        return " ".join(parts)

    def iter_works(
        self,
        filters: dict[str, Any],
        per_page: int = 200,
        max_works: int | None = None,
        select: Iterable[str] = SELECT_FIELDS,
        sample: int | None = None,
        seed: int = 42,
    ) -> Iterator[dict[str, Any]]:
        """Yield raw work records matching ``filters``.

        ``sample`` asks OpenAlex for a reproducible random sample of that many
        works (with ``seed``; at most 10,000).

        With an API key, cursor paging is used and there is no limit. Without
        one, OpenAlex only allows basic paging, which stops at
        :data:`MAX_BASIC_PAGING` results; a warning says so when results are
        left out.
        """
        params: dict[str, Any] = {
            "filter": build_filter(filters),
            "select": ",".join(select),
            "per-page": per_page,
            **WITH_RETRACTED,
        }
        if sample is not None:
            if not 1 <= sample <= MAX_BASIC_PAGING:
                raise ValueError(f"sample must be between 1 and {MAX_BASIC_PAGING:,}.")
            params.update({"sample": sample, "seed": seed})
        use_cursor = bool(self.api_key) and sample is None
        if use_cursor:
            params["cursor"] = "*"
        else:
            params["page"] = 1
        yielded = seen = 0
        while True:
            page = self.get("works", params)
            results = page.get("results", [])
            seen += len(results)
            for work in results:
                yield work
                yielded += 1
                if max_works is not None and yielded >= max_works:
                    return
            meta = page.get("meta", {}) or {}
            if not results:
                return
            if use_cursor:
                cursor = meta.get("next_cursor")
                if not cursor:
                    return
                params = {**params, "cursor": cursor}
            else:
                total = meta.get("count") or 0
                if seen >= total:
                    return
                if params["page"] * per_page >= MAX_BASIC_PAGING:
                    warnings.warn(
                        f"OpenAlex matched {total:,} works but, without an API key, only the "
                        f"first {MAX_BASIC_PAGING:,} can be downloaded. Get a free key at "
                        "https://openalex.org/settings/api and set OPENALEX_API_KEY.",
                        UserWarning, stacklevel=3)
                    return
                params = {**params, "page": params["page"] + 1}

    def group_counts(
        self, filters: dict[str, Any], group_by: str, *, by_key: bool = False
    ) -> pd.Series:
        """Count works matching ``filters`` per value of ``group_by``, in one request.

        The index holds display names, or OpenAlex keys (ids) with ``by_key=True``;
        ``attrs["names"]`` maps keys to names and ``attrs["total"]`` is the total.
        """
        page = self.get("works", {"filter": build_filter(filters), "group_by": group_by,
                                  **WITH_RETRACTED})
        groups = page.get("group_by", []) or []
        label = "key" if by_key else "key_display_name"
        counts = pd.Series(
            {str(g.get(label) or g.get("key")): int(g["count"]) for g in groups},
            dtype="int64",
        )
        counts.attrs["total"] = page.get("meta", {}).get("count")
        counts.attrs["names"] = {short_id(str(g.get("key"))): g.get("key_display_name")
                                 for g in groups}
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
            value = "|".join(_quoted(str(v)) for v in value)
        elif isinstance(value, bool):
            value = str(value).lower()
        parts.append(f"{key}:{value}")
    return ",".join(parts)


def _quoted(value: str) -> str:
    """Quote a value with a comma (some DOIs have one), as commas separate filters."""
    return f'"{value}"' if "," in value and not value.startswith('"') else value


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
    search: str | None = None,
    exclude_paratext: bool = True,
    include_references: bool = False,
    include_abstracts: bool = False,
    max_works: int | None = None,
    sample: int | None = None,
    seed: int = 42,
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
    search:
        Words to find in titles and abstracts (OpenAlex's
        ``title_and_abstract.search``): ``'"paper mill" OR "tortured phrases"'``.
        Quote phrases; ``AND``, ``OR`` and ``NOT`` combine terms. The usual
        starting point for a literature to map with :mod:`metascience.mapping`.
    exclude_paratext:
        Leave out paratext (covers, tables of contents, front matter), which
        would otherwise distort the indicators. On by default.
    include_references:
        Add a ``referenced_works`` column (list of OpenAlex ids), needed by
        :func:`metascience.cited_retracted`. Makes downloads larger.
    include_abstracts:
        Add an ``abstract`` column, rebuilt from OpenAlex's inverted index.
        Needed by :func:`metascience.forensics.tortured_phrases`. Not every
        work has an abstract in OpenAlex.
    max_works:
        Stop after this many works (handy for quick looks). OpenAlex returns
        the most cited works first, so a capped download is **not** a
        representative sample: use ``sample`` for that.
    sample, seed:
        Download a reproducible random sample of ``sample`` works (at most
        10,000). The same ``seed`` gives the same sample.

    Returns
    -------
    pandas.DataFrame
        One row per work, with the columns in :data:`COLUMNS`. ``df.attrs``
        records how the table was made (see :func:`metascience.provenance`).
    """
    if search:
        filters = {**(filters or {}), "title_and_abstract.search": search}
    all_filters = make_filters(ror, years, types, filters, exclude_paratext)
    client = client or OpenAlexClient()
    select = (SELECT_FIELDS + (("referenced_works",) if include_references else ())
              + (("abstract_inverted_index",) if include_abstracts else ()))
    works = works_to_frame(
        client.iter_works(all_filters, max_works=max_works, select=select, sample=sample,
                          seed=seed),
        include_references=include_references,
        include_abstracts=include_abstracts,
    )
    return stamp(
        works,
        source="OpenAlex",
        query={"filter": build_filter(all_filters), "max_works": max_works,
               "sample": sample, "seed": seed if sample else None,
               "order": "random sample" if sample else "OpenAlex default (most cited first)"},
        retrieved=client.last_retrieved,
        total_results=client.last_meta.get("count"),
    )



def fetch_citing_works(
    ids: Iterable[str] | pd.DataFrame,
    *,
    max_per_work: int | None = 2000,
    include_references: bool = True,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Download the works that cite each of ``ids`` (OpenAlex's ``cites`` filter).

    ``ids`` are OpenAlex work ids or a works table (its ``openalex_id``).
    With ``include_references`` (the default) the result has the reference
    lists that :func:`metascience.disruption`, self-citation and citation
    forensics need: combine it with the cited works,
    ``pd.concat([works, citing])``. One query per work; ``max_per_work``
    caps very cited works (most cited citing works first).
    """
    if isinstance(ids, pd.DataFrame):
        ids = ids["openalex_id"].dropna().tolist()
    client = client or OpenAlexClient()
    frames = []
    for wid in dict.fromkeys(short_id(str(i)) or str(i) for i in ids):
        frames.append(fetch_works(filters={"cites": wid}, max_works=max_per_work,
                                  include_references=include_references, client=client))
    out = (pd.concat(frames, ignore_index=True).drop_duplicates("openalex_id")
           .reset_index(drop=True)) if frames else works_to_frame(
               [], include_references=include_references)
    return stamp(out, source="OpenAlex", query={"cites": "each of the given works",
                                                 "max_per_work": max_per_work},
                 retrieved=client.last_retrieved)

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
    works: Iterable[dict[str, Any]],
    include_references: bool = False,
    include_abstracts: bool = False,
) -> pd.DataFrame:
    """Flatten raw OpenAlex work records into a :class:`pandas.DataFrame`."""
    rows = [_flatten(w, include_references, include_abstracts) for w in works]
    columns = (list(COLUMNS) + (["referenced_works"] if include_references else [])
               + (["abstract"] if include_abstracts else []))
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
            "fwci": "Float64",
            "citation_percentile": "Float64",
            "top_10_percent": "boolean",
            "top_1_percent": "boolean",
            "apc_list_usd": "Float64",
            "apc_paid_usd": "Float64",
            "has_ai_disclosure": "boolean",
            "n_countries": "Int64",
            "n_institutions": "Int64",
            "source_in_doaj": "boolean",
            "source_is_core": "boolean",
            "source_suspected_hijacked": "boolean",
            "max_affiliations_per_author": "Int64",
        }
    )


def short_id(openalex_id: str | None) -> str | None:
    """``https://openalex.org/W123`` -> ``W123``."""
    if not openalex_id:
        return None
    return openalex_id.removeprefix("https://openalex.org/")


def _usd(value: Any) -> float | None:
    return (value or {}).get("value_usd") if isinstance(value, dict) else None


def _names(items: Any) -> list[str]:
    return [i.get("display_name") for i in items or [] if i.get("display_name")]


def _name(value: Any) -> str | None:
    return value.get("display_name") if isinstance(value, dict) else value


def abstract_from_index(index: dict[str, list[int]] | None) -> str | None:
    """Rebuild an abstract from OpenAlex's ``abstract_inverted_index``."""
    if not index:
        return None
    positions = [(pos, word) for word, poss in index.items() for pos in poss]
    return " ".join(word for _, word in sorted(positions))


def _flatten(
    work: dict[str, Any], include_references: bool = False, include_abstracts: bool = False
) -> dict[str, Any]:
    oa = work.get("open_access") or {}
    best = work.get("best_oa_location") or {}
    primary = work.get("primary_location") or {}
    src = primary.get("source") or {}
    source = src.get("display_name")
    authorships = work.get("authorships") or []
    percentile = work.get("citation_normalized_percentile") or {}
    topic = work.get("primary_topic") or {}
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
        "fwci": work.get("fwci"),
        "citation_percentile": percentile.get("value"),
        "top_10_percent": percentile.get("is_in_top_10_percent"),
        "top_1_percent": percentile.get("is_in_top_1_percent"),
        "apc_list_usd": _usd(work.get("apc_list")),
        "apc_paid_usd": _usd(work.get("apc_paid")),
        "has_ai_disclosure": work.get("has_ai_disclosure"),
        "study_designs": _names(work.get("study_designs")),
        "sdgs": _names(work.get("sustainable_development_goals")),
        "topic": topic.get("display_name"),
        "subfield": _name(topic.get("subfield")),
        "field": _name(topic.get("field")),
        "domain": _name(topic.get("domain")),
        "n_countries": work.get("countries_distinct_count"),
        "n_institutions": work.get("institutions_distinct_count"),
        "source_id": short_id(src.get("id")),
        "source_in_doaj": src.get("is_in_doaj"),
        "source_is_core": src.get("is_core"),
        "source_suspected_hijacked": src.get("is_suspected_hijacked"),
        "author_ids": [short_id((a.get("author") or {}).get("id")) for a in authorships
                       if (a.get("author") or {}).get("id")],
        "institution_ids": sorted({str(short_id(i.get("id"))) for a in authorships
                                   for i in a.get("institutions") or [] if i.get("id")}),
        "countries": sorted({c for a in authorships for c in a.get("countries") or []}),
        "max_affiliations_per_author": max(
            (len(a.get("institutions") or []) for a in authorships), default=0),
        "author_names": [(a.get("author") or {}).get("display_name") for a in authorships
                         if (a.get("author") or {}).get("id")],
        "keywords": _names(work.get("keywords")),
    }
    if include_references:
        row["referenced_works"] = [short_id(r) for r in work.get("referenced_works") or []]
    if include_abstracts:
        row["abstract"] = abstract_from_index(work.get("abstract_inverted_index"))
    return row


#: What :func:`suggest` looks for, and the filter of :func:`fetch_works` each one fills.
SUGGEST_KINDS: dict[str, str] = {
    "sources": "primary_location.source.id",
    "institutions": "authorships.institutions.lineage",
    "topics": "primary_topic.id",
    "authors": "authorships.author.id",
    "funders": "funders.id",
}


def suggest(kind: str, text: str, *, client: OpenAlexClient | None = None) -> pd.DataFrame:
    """Return the journals, institutions, topics, authors or funders whose name starts as ``text``.

    ``kind`` is one of :data:`SUGGEST_KINDS`. The ``id`` column goes into
    :func:`fetch_works`'s ``filters`` under the ``filter`` column, e.g.
    ``filters={"primary_location.source.id": "S148561398"}``; several ids are
    joined with ``"|"`` (any of them).
    """
    if kind not in SUGGEST_KINDS:
        raise ValueError(f"kind must be one of {sorted(SUGGEST_KINDS)}")
    columns = ["id", "name", "hint", "works", "filter"]
    if len(text.strip()) < 2:
        return pd.DataFrame(columns=columns)
    client = client or OpenAlexClient()
    page = client.get(f"autocomplete/{kind}", {"q": text.strip()})
    rows = [
        {
            "id": str(r.get("id", "")).rsplit("/", 1)[-1],
            "name": r.get("display_name"),
            "hint": r.get("hint"),
            "works": r.get("works_count"),
            "filter": SUGGEST_KINDS[kind],
        }
        for r in page.get("results", [])
    ]
    return pd.DataFrame(rows, columns=columns)
