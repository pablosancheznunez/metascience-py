"""Open access status from Unpaywall, as a second opinion on OpenAlex.

Unpaywall requires an e-mail address with every request. Pass ``email=`` or
set ``UNPAYWALL_EMAIL``. The address is sent to Unpaywall but never cached.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from pathlib import Path

import pandas as pd
import requests

from ._http import APIError, JSONClient, normalize_doi
from .provenance import stamp

API_URL = "https://api.unpaywall.org/v2"

COLUMNS = ("doi", "found", "is_oa", "oa_status", "license", "host_type", "version")


class UnpaywallError(APIError):
    """Raised when Unpaywall keeps failing or answers with an error."""


class UnpaywallClient(JSONClient):
    """Unpaywall client (cached, with retries)."""

    base_url = API_URL
    error_class = UnpaywallError

    def __init__(
        self,
        email: str | None = None,
        cache_dir: str | Path | None = ".metascience_cache",
        max_age: float | None = None,
        max_retries: int = 5,
        timeout: float = 30.0,
        session: requests.Session | None = None,
    ) -> None:
        super().__init__(cache_dir, max_age, max_retries, timeout, session)
        self.email = email if email is not None else os.environ.get("UNPAYWALL_EMAIL")
        if not self.email:
            raise ValueError("Unpaywall needs an e-mail: pass email= or set UNPAYWALL_EMAIL.")


def unpaywall_status(dois: Iterable[str], *, client: UnpaywallClient | None = None,
                     email: str | None = None) -> pd.DataFrame:
    """Look up DOIs in Unpaywall (one request per DOI, cached)."""
    client = client or UnpaywallClient(email=email)
    rows = []
    for doi in dict.fromkeys(d for d in (normalize_doi(x) for x in dois) if d):
        data = client.get_json(doi, private_params={"email": client.email}, missing_ok=True)
        if data is None:
            rows.append({"doi": doi, "found": False})
            continue
        best = data.get("best_oa_location") or {}
        rows.append(
            {
                "doi": doi,
                "found": True,
                "is_oa": data.get("is_oa"),
                "oa_status": data.get("oa_status"),
                "license": best.get("license"),
                "host_type": best.get("host_type"),
                "version": best.get("version"),
            }
        )
    out = pd.DataFrame(rows, columns=list(COLUMNS)).astype({"found": "boolean",
                                                             "is_oa": "boolean"})
    return stamp(out, source="Unpaywall", query={"dois": len(out)},
                 retrieved=client.last_retrieved)


def oa_agreement(works: pd.DataFrame, unpaywall: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Compare OpenAlex and Unpaywall open access status for the same DOIs.

    Returns
    -------
    (table, agreement)
        A cross-tabulation (OpenAlex status in rows, Unpaywall in columns)
        and the share of DOIs where both sources give the same status.
    """
    left = works.dropna(subset=["doi"])[["doi", "oa_status"]].astype(object)
    found = unpaywall["found"].eq(True).fillna(False).astype(bool)
    right = unpaywall[found][["doi", "oa_status"]].astype(object)
    both = left.merge(right, on="doi", suffixes=("_openalex", "_unpaywall"))
    table = pd.crosstab(both["oa_status_openalex"], both["oa_status_unpaywall"])
    agreement = float((both["oa_status_openalex"] == both["oa_status_unpaywall"]).mean()) \
        if len(both) else float("nan")
    return table, agreement
