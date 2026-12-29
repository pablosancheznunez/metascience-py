"""Retraction, correction and expression-of-concern notices from Crossref.

Crossref links each notice to the work it updates (``update-to``). Since 2023
these links include the Retraction Watch database, so for every DOI we can
know *what* happened (retraction, correction, expression of concern...),
*when*, and from which source.

Crossref asks heavy users to identify themselves with an e-mail address (the
"polite pool"): pass ``mailto=`` or set ``CROSSREF_MAILTO``. It is optional.
"""

from __future__ import annotations

import io
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pandas as pd
import requests

from ._http import APIError, JSONClient, batched, normalize_doi
from .provenance import stamp

API_URL = "https://api.crossref.org"

NOTICE_COLUMNS = (
    "doi",
    "update_type",
    "label",
    "update_date",
    "notice_doi",
    "notice_title",
    "update_source",
    "record_id",
)


class CrossrefError(APIError):
    """Raised when Crossref keeps failing or answers with an error."""


class CrossrefClient(JSONClient):
    """Crossref REST API client (cached, with retries)."""

    base_url = API_URL
    error_class = CrossrefError

    def __init__(
        self,
        mailto: str | None = None,
        cache_dir: str | Path | None = ".metascience_cache",
        max_age: float | None = None,
        max_retries: int = 5,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        super().__init__(cache_dir, max_age, max_retries, timeout, session)
        self.mailto = mailto if mailto is not None else os.environ.get("CROSSREF_MAILTO")

    def works(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        """All items of a ``/works`` query, following Crossref cursors."""
        params = {"rows": 1000, "cursor": "*", **params}
        items: list[dict[str, Any]] = []
        while True:
            data = self.get_json("works", params, private_params={"mailto": self.mailto})
            message = (data or {}).get("message", {})
            page = message.get("items", []) or []
            items.extend(page)
            cursor = message.get("next-cursor")
            if not page or not cursor or len(page) < params["rows"]:
                return items
            params = {**params, "cursor": cursor}


def _notice(
    doi: str, upd: dict[str, Any], notice_doi: str | None, title: str | None
) -> dict[str, Any]:
    parts = (upd.get("updated") or {}).get("date-parts") or [[None]]
    return {
        "doi": doi,
        "update_type": upd.get("type"),
        "label": upd.get("label"),
        "update_date": _date(parts[0]),
        "notice_doi": normalize_doi(notice_doi),
        "notice_title": title,
        "update_source": upd.get("source"),
        "record_id": upd.get("record-id"),
    }


def update_notices(
    dois: Iterable[str],
    *,
    batch_size: int = 20,
    client: CrossrefClient | None = None,
) -> pd.DataFrame:
    """Find every notice (retraction, correction, ...) that updates the given DOIs.

    Returns
    -------
    pandas.DataFrame
        One row per notice, columns :data:`NOTICE_COLUMNS`. ``update_type`` is
        Crossref's type (``retraction``, ``correction``,
        ``expression_of_concern``, ``withdrawal``...). DOIs without notices
        do not appear.
    """
    wanted = sorted({d for d in (normalize_doi(x) for x in dois) if d})
    client = client or CrossrefClient()
    rows = []
    # Crossref reads a comma as the end of a filter: these DOIs are asked for one by one.
    for doi in (d for d in wanted if "," in d):
        data = client.get_json(
            f"works/{quote(doi, safe='')}",
            private_params={"mailto": client.mailto},
            missing_ok=True,
        )
        for upd in ((data or {}).get("message") or {}).get("updated-by") or []:
            rows.append(_notice(doi, upd, upd.get("DOI"), None))
    for batch in batched([d for d in wanted if "," not in d], batch_size):
        batch_set = set(batch)
        flt = ",".join(f"updates:{d}" for d in batch)
        for item in client.works({"filter": flt}):
            titles = item.get("title") or [None]
            for upd in item.get("update-to") or []:
                target = normalize_doi(upd.get("DOI"))
                if target is None or target not in batch_set:
                    continue
                rows.append(_notice(target, upd, item.get("DOI"), titles[0]))
    out = pd.DataFrame(rows, columns=list(NOTICE_COLUMNS))
    if not out.empty:
        out = out.drop_duplicates(["doi", "update_type", "notice_doi"]).sort_values(
            ["doi", "update_date"]).reset_index(drop=True)
    out["update_date"] = pd.to_datetime(out["update_date"], errors="coerce")
    return stamp(out, source="Crossref", query={"updates": len(wanted)},
                 retrieved=client.last_retrieved)


def retraction_dates(notices: pd.DataFrame) -> pd.Series:
    """Earliest retraction date per DOI, from :func:`update_notices`."""
    retractions = notices[notices["update_type"].eq("retraction")]
    return retractions.groupby("doi")["update_date"].min().rename("retraction_date")


def _date(parts: list[Any]) -> str | None:
    if not parts or parts[0] is None:
        return None
    year, month, day = (list(parts) + [1, 1])[:3]
    return f"{int(year):04d}-{int(month or 1):02d}-{int(day or 1):02d}"


#: Crossref's copy of the Retraction Watch database (CSV, updated every working day).
RETRACTION_WATCH_URL = "https://api.labs.crossref.org/data/retractionwatch"

_RW_COLUMNS = {
    "Record ID": "rw_id", "Title": "title", "Subject": "subject", "Institution": "institution",
    "Journal": "journal", "Publisher": "publisher", "Country": "country", "Author": "authors",
    "ArticleType": "article_type", "RetractionDate": "retraction_date",
    "RetractionDOI": "retraction_doi", "OriginalPaperDate": "original_date",
    "OriginalPaperDOI": "doi", "RetractionNature": "nature", "Reason": "reasons",
    "Paywalled": "paywalled", "Notes": "notes", "OriginalPaperPubMedID": "pmid",
    "RetractionPubMedID": "retraction_pmid", "URLS": "urls",
}


def read_retraction_watch(
    path: str | Path | None = None,
    *,
    mailto: str | None = None,
    save_to: str | Path | None = None,
    timeout: float = 300.0,
) -> pd.DataFrame:
    """Read the Retraction Watch database, with tidy column names and normalized DOIs.

    Parameters
    ----------
    path:
        A local copy of the CSV. Recommended: download it once (``save_to``),
        record the date and cite the version you used.
    mailto:
        Your e-mail, which Crossref asks for when downloading (by default
        ``CROSSREF_MAILTO``).
    save_to:
        Where to keep the downloaded CSV.
    timeout:
        Seconds to wait for the download (the file is about 50 MB).

    Returns
    -------
    pandas.DataFrame
        One row per notice: ``doi`` (of the original paper), ``nature``
        (Retraction, Correction, Expression of concern, Reinstatement),
        ``reasons`` (separated by ``;``), ``retraction_date``,
        ``original_date``, ``journal``, ``publisher``, ``country``,
        ``subject`` and the other fields of the database.
    """
    if path is None:
        mailto = mailto if mailto is not None else os.environ.get("CROSSREF_MAILTO")
        url = RETRACTION_WATCH_URL + (f"?{mailto}" if mailto else "")
        res = requests.get(url, timeout=timeout,
                           headers={"User-Agent": "metascience-python (Retraction Watch)"})
        if not res.ok:
            raise CrossrefError(f"Retraction Watch data not available (HTTP {res.status_code}).")
        if save_to is not None:
            Path(save_to).write_bytes(res.content)
        raw = pd.read_csv(io.BytesIO(res.content), dtype=str, encoding_errors="replace")
        source = url.split("?")[0]
    else:
        raw = pd.read_csv(path, dtype=str, encoding_errors="replace")
        source = str(path)
    d = raw.rename(columns=_RW_COLUMNS)
    for c in ("doi", "retraction_doi"):
        if c in d:
            d[c] = d[c].map(lambda v: normalize_doi(v) if isinstance(v, str)
                            and v.strip().lower() not in ("", "unavailable") else None)
    for c in ("retraction_date", "original_date"):
        if c in d:
            d[c] = pd.to_datetime(d[c], errors="coerce", format="mixed").dt.strftime("%Y-%m-%d")
    return stamp(d, source=f"Retraction Watch ({source})", query={})
