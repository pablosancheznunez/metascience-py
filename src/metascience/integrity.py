"""Research integrity indicators.

Retraction data in OpenAlex comes largely from Crossref, which includes the
Retraction Watch database. A work flagged as retracted here should still be
checked at the source before drawing conclusions about it.
"""

from __future__ import annotations

import pandas as pd

from .openaccess import _as_list, _require


def retracted(works: pd.DataFrame) -> pd.DataFrame:
    """Return only the works flagged as retracted."""
    _require(works, ["is_retracted"])
    return works[works["is_retracted"].fillna(False).astype(bool)].reset_index(drop=True)


def integrity_summary(works: pd.DataFrame, by: str | list[str] | None = None) -> pd.DataFrame:
    """Summary of transparency and integrity signals.

    Columns
    -------
    n:
        Number of works.
    retracted:
        Number of retracted works.
    retraction_rate:
        ``retracted / n``.
    orcid_coverage:
        Share of authorships that carry an ORCID.
    funder_declared:
        Share of works with at least one funder.
    """
    needed = ["is_retracted", "n_authors", "n_authors_orcid", "has_funder"]
    _require(works, needed + _as_list(by))

    data = works.assign(
        _retracted=works["is_retracted"].fillna(False).astype(int),
        _funder=works["has_funder"].fillna(False).astype(int),
        _authors=works["n_authors"].fillna(0).astype(int),
        _orcid=works["n_authors_orcid"].fillna(0).astype(int),
    )
    if by is None:
        grouped = data.assign(_all="all").groupby("_all")
    else:
        grouped = data.groupby(by)

    out = grouped.agg(
        n=("_retracted", "size"),
        retracted=("_retracted", "sum"),
        _funder=("_funder", "sum"),
        _authors=("_authors", "sum"),
        _orcid=("_orcid", "sum"),
    )
    out["retraction_rate"] = out["retracted"] / out["n"]
    out["orcid_coverage"] = out["_orcid"] / out["_authors"].where(out["_authors"] > 0)
    out["funder_declared"] = out["_funder"] / out["n"]
    out = out[["n", "retracted", "retraction_rate", "orcid_coverage", "funder_declared"]]
    if by is None:
        out.index.name = None
    return out
