"""Data quality checks, to run before trusting any indicator."""

from __future__ import annotations

import warnings

import pandas as pd

from .provenance import inherit

#: Above this share of missing values a column is flagged.
DEFAULT_THRESHOLD = 0.10


def quality_report(
    works: pd.DataFrame, *, threshold: float = DEFAULT_THRESHOLD, warn: bool = False
) -> pd.DataFrame:
    """Share of problematic records per check.

    Checks: missing DOI, source, language and year; works with no authors;
    unknown open access status; paratext still present; duplicated DOIs; and,
    when the download was capped, how many results were left out.

    Parameters
    ----------
    threshold:
        Shares above this value are marked in the ``flag`` column.
    warn:
        Also emit a :class:`UserWarning` for each flagged check.

    Returns
    -------
    pandas.DataFrame
        Index: check name. Columns ``n`` (records affected), ``share`` and ``flag``.
    """
    n = len(works)
    checks: dict[str, int] = {}

    def missing(col: str) -> None:
        if col in works.columns:
            checks[f"missing_{col}"] = int(works[col].isna().sum())

    for col in ("doi", "source", "language", "year"):
        missing(col)
    if "n_authors" in works.columns:
        checks["no_authors"] = int(works["n_authors"].fillna(0).eq(0).sum())
    if "oa_status" in works.columns:
        checks["unknown_oa_status"] = int(works["oa_status"].eq("unknown").sum())
    if "is_paratext" in works.columns:
        checks["paratext"] = int(works["is_paratext"].eq(True).fillna(False).astype(bool).sum())
    if "doi" in works.columns:
        dois = works["doi"].dropna()
        checks["duplicated_doi"] = int(dois.duplicated().sum())

    out = pd.DataFrame({"n": pd.Series(checks, dtype="int64")})
    out["share"] = out["n"] / n if n else float("nan")

    prov = works.attrs.get("provenance", {})
    total = prov.get("total_results")
    if total and total > n:
        out.loc["not_downloaded", ["n", "share"]] = [total - n, (total - n) / total]

    out["n"] = out["n"].astype("int64")
    out["flag"] = out["share"] > threshold
    if warn:
        for name, row in out[out["flag"]].iterrows():
            warnings.warn(f"{name}: {row['share']:.1%} of records", UserWarning, stacklevel=2)
    return inherit(out, works, f"quality_report(threshold={threshold})")
