"""Retraction, correction and expression-of-concern notices from Crossref.

Crossref links each notice to the work it updates (``update-to``). Since 2023
these links include the Retraction Watch database, so for every DOI we can
know *what* happened (retraction, correction, expression of concern...),
*when*, and from which source.

Crossref asks heavy users to identify themselves with an e-mail address (the
"polite pool"): pass ``mailto=`` or set ``CROSSREF_MAILTO``. It is optional.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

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
    for batch in batched(wanted, batch_size):
        batch_set = set(batch)
        flt = ",".join(f"updates:{d}" for d in batch)
        for item in client.works({"filter": flt}):
            titles = item.get("title") or [None]
            for upd in item.get("update-to") or []:
                target = normalize_doi(upd.get("DOI"))
                if target not in batch_set:
                    continue
                parts = (upd.get("updated") or {}).get("date-parts") or [[None]]
                rows.append(
                    {
                        "doi": target,
                        "update_type": upd.get("type"),
                        "label": upd.get("label"),
                        "update_date": _date(parts[0]),
                        "notice_doi": normalize_doi(item.get("DOI")),
                        "notice_title": titles[0],
                        "update_source": upd.get("source"),
                        "record_id": upd.get("record-id"),
                    }
                )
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
