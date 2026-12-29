"""Research integrity indicators.

Retraction data in OpenAlex comes largely from Crossref, which includes the
Retraction Watch database. A work flagged as retracted here should still be
checked at the source before drawing conclusions about it, and a retraction
is a signal, not a verdict about the authors.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from ._http import batched
from .crossref import CrossrefClient, retraction_dates, update_notices
from .openaccess import _as_list, _require
from .openalex import OpenAlexClient, build_filter, works_to_frame
from .provenance import inherit, stamp
from .stats import wilson_ci

CITED_COLUMNS = (
    "citing_id",
    "citing_doi",
    "citing_year",
    "retracted_id",
    "retracted_doi",
    "retracted_title",
    "retracted_year",
)


def retracted(works: pd.DataFrame) -> pd.DataFrame:
    """Return only the works flagged as retracted."""
    _require(works, ["is_retracted"])
    out = works[works["is_retracted"].eq(True).fillna(False).astype(bool)].reset_index(drop=True)
    return inherit(out, works, "retracted()")


def integrity_summary(
    works: pd.DataFrame, by: str | list[str] | None = None, *, level: float = 0.95
) -> pd.DataFrame:
    """Summary of transparency and integrity signals.

    Columns
    -------
    n:
        Number of works.
    retracted:
        Number of retracted works.
    retraction_rate, retraction_ci_low, retraction_ci_high:
        ``retracted / n`` and its Wilson confidence interval at ``level``.
    orcid_coverage:
        Share of authorships that carry an ORCID.
    funder_declared:
        Share of works with at least one funder.
    """
    needed = ["is_retracted", "n_authors", "n_authors_orcid", "has_funder"]
    _require(works, needed + _as_list(by))

    data = works.assign(
        _retracted=works["is_retracted"].eq(True).fillna(False).astype(int),
        _funder=works["has_funder"].eq(True).fillna(False).astype(int),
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
    out["retraction_ci_low"], out["retraction_ci_high"] = wilson_ci(
        out["retracted"], out["n"], level
    )
    out["orcid_coverage"] = out["_orcid"] / out["_authors"].where(out["_authors"] > 0)
    out["funder_declared"] = out["_funder"] / out["n"]
    out = out[["n", "retracted", "retraction_rate", "retraction_ci_low",
               "retraction_ci_high", "orcid_coverage", "funder_declared"]]
    if by is None:
        out.index.name = None
    return inherit(out, works, f"integrity_summary(by={by!r}, level={level})")


def cited_retracted(
    works: pd.DataFrame,
    *,
    batch_size: int = 100,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Find the references of ``works`` that point to retracted works.

    ``works`` must come from ``fetch_works(..., include_references=True)``.
    References are checked against OpenAlex in batches of ``batch_size``
    (at most 100, the OpenAlex limit): about one request per 100 distinct
    references.

    Returns
    -------
    pandas.DataFrame
        One row per (citing work, retracted reference), columns
        :data:`CITED_COLUMNS`. Use :func:`citations_after_retraction` to see
        which citations were made after the retraction.
    """
    if "referenced_works" not in works.columns:
        raise KeyError(
            "No 'referenced_works' column: use fetch_works(..., include_references=True)."
        )
    if not 1 <= batch_size <= 100:
        raise ValueError("batch_size must be between 1 and 100 (OpenAlex limit).")
    refs = works[["openalex_id", "doi", "year", "referenced_works"]].explode("referenced_works")
    refs = refs.dropna(subset=["referenced_works"])
    refs["referenced_works"] = refs["referenced_works"].astype(object)
    unique_refs = sorted(set(refs["referenced_works"]))

    client = client or OpenAlexClient()
    found: list[Any] = []
    for batch in batched(unique_refs, batch_size):
        flt = {"openalex": batch, "is_retracted": True}
        found.extend(client.iter_works(flt, per_page=batch_size,
                                       select=("id", "doi", "title", "publication_year")))
    retracted_works = works_to_frame(found)[["openalex_id", "doi", "title", "year"]]
    retracted_works.columns = ["retracted_id", "retracted_doi", "retracted_title",
                               "retracted_year"]

    refs = refs.rename(columns={"openalex_id": "citing_id", "doi": "citing_doi",
                                "year": "citing_year", "referenced_works": "retracted_id"})
    out = refs.merge(retracted_works, on="retracted_id")[list(CITED_COLUMNS)]
    out = out.reset_index(drop=True)
    return stamp(out, source="OpenAlex",
                 query={"filter": build_filter({"openalex": ["..."], "is_retracted": True}),
                        "references_checked": len(unique_refs)},
                 retrieved=client.last_retrieved, citing_works=len(works))


def citations_after_retraction(
    cited: pd.DataFrame, *, client: CrossrefClient | None = None
) -> pd.DataFrame:
    """Add retraction dates (from Crossref) to :func:`cited_retracted` output.

    Adds ``retraction_date`` and ``cited_after_retraction``: ``True`` when the
    citing work was published in a later year than the retraction, ``False``
    when earlier, and ``<NA>`` when it is the same year or the date is unknown
    (publication dates are only reliable to the year).
    """
    notices = update_notices(cited["retracted_doi"].dropna().unique(), client=client)
    dates = retraction_dates(notices)
    out = cited.merge(dates, left_on="retracted_doi", right_index=True, how="left")
    retraction_year = out["retraction_date"].dt.year.astype("Int64")
    citing_year = out["citing_year"].astype("Int64")
    after = pd.Series(pd.NA, index=out.index, dtype="boolean")
    after[citing_year > retraction_year] = True
    after[citing_year < retraction_year] = False
    out["cited_after_retraction"] = after
    return inherit(out, cited, "citations_after_retraction()")


def retraction_summary(cited: pd.DataFrame) -> pd.DataFrame:
    """Per citing work: how many retracted references, and how many cited after retraction."""
    agg = {"retracted_references": ("retracted_id", "nunique")}
    if "cited_after_retraction" in cited.columns:
        after = cited["cited_after_retraction"].eq(True).fillna(False)
        cited = cited.assign(_after=after.astype(int))
        agg["cited_after_retraction"] = ("_after", "sum")
    out = cited.groupby(["citing_id", "citing_doi", "citing_year"], dropna=False).agg(**agg)
    return inherit(out.reset_index(), cited, "retraction_summary()")



def match_retractions(works: pd.DataFrame, rw: pd.DataFrame | None = None) -> pd.DataFrame:
    """Which works were retracted, corrected or received an expression of concern.

    Uses the Retraction Watch database (``rw``, from
    :func:`metascience.read_retraction_watch`), matched by DOI, and
    OpenAlex's ``is_retracted``. Retraction Watch adds corrections and
    expressions of concern, the reasons and the date of each notice.

    Returns
    -------
    pandas.DataFrame
        ``openalex_id``, ``doi``, ``openalex_retracted``, ``retracted`` (by
        either source), ``rw_nature`` (all notices, separated by ``;``),
        ``rw_reasons`` and ``retraction_date`` (of the retraction itself, not of
        an earlier correction or expression of concern).
    """
    _require(works, ["openalex_id", "doi"])
    out = works[["openalex_id", "doi"]].astype({"doi": object})
    flag = works["is_retracted"] if "is_retracted" in works else pd.Series(False, index=works.index)
    out["openalex_retracted"] = flag.eq(True).fillna(False).astype(bool).to_numpy()
    if rw is not None and len(rw):
        r = rw.dropna(subset=["doi"])
        g = r.groupby("doi")
        nature = r["nature"].astype(object).fillna("").astype(str)
        is_retraction = nature.str.strip().str.lower().eq("retraction")
        info = pd.DataFrame({
            "rw_nature": g["nature"].agg(lambda s: "; ".join(sorted(set(s.dropna())))),
            "rw_reasons": g["reasons"].agg(lambda s: " ".join(sorted(set(s.dropna())))),
            "retraction_date": r[is_retraction].groupby("doi")["retraction_date"].min(),
            "_rw": is_retraction.groupby(r["doi"]).any(),
        }).rename_axis("doi").reset_index()
        out = out.merge(info, on="doi", how="left")
    else:
        out = out.assign(rw_nature=None, rw_reasons=None, retraction_date=None, _rw=False)
    out["retracted"] = out["openalex_retracted"] | out["_rw"].astype("boolean").fillna(False)
    out["retracted"] = out["retracted"].astype(bool)
    out = out[["openalex_id", "doi", "openalex_retracted", "retracted", "rw_nature", "rw_reasons",
               "retraction_date"]]
    return inherit(out, works, "match_retractions()")

__all__ = [
    "citations_after_retraction",
    "cited_retracted",
    "integrity_summary",
    "match_retractions",
    "retracted",
    "retraction_summary",
]
