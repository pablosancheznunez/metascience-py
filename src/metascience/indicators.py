"""Bibliometric indicators: production and citation impact.

They are given per author, institution, country or source (journal).

Counts are given whole (a work counts once for each unit) and fractional (a
work's credit is divided equally among its units), because rankings change
with the counting method (Waltman & van Eck, 2015). Citation impact is
normalised within the set of works (by field, year and type) and also taken
from OpenAlex's field-weighted citation impact (``fwci``), which uses all of
OpenAlex as reference.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from .mapping import _items
from .openaccess import _require
from .provenance import inherit

__all__ = ["h_index", "normalised_citations", "production", "unit_impact"]

_UNITS = {
    "author": ("author_ids", "author_names"),
    "institution": ("institution_ids", None),
    "country": ("countries", None),
    "source": ("source_id", "source"),
}


def h_index(citations: Sequence[float] | pd.Series) -> int:
    """Return the h-index of a set of citation counts (Hirsch, 2005).

    Examples
    --------
    >>> h_index([10, 8, 5, 4, 3])
    4

    """
    c = np.sort(np.asarray(pd.Series(citations).dropna(), dtype=float))[::-1]
    return int((c >= np.arange(1, len(c) + 1)).sum())


def _links(works: pd.DataFrame, by: str, id_column: str) -> pd.DataFrame:
    """Return one row per work and unit: the unit's ``id``, ``name`` and fractional ``share``."""
    if by not in _UNITS:
        raise ValueError(f"by must be one of {', '.join(_UNITS)}.")
    col, name_col = _UNITS[by]
    _require(works, [id_column, col])
    rows = []
    names = works[name_col] if name_col and name_col in works else None
    for i, (wid, value) in enumerate(zip(works[id_column], works[col], strict=True)):
        ids = (
            [value]
            if by == "source" and pd.notna(value)
            else ([] if by == "source" else _items(value))
        )
        ids = list(dict.fromkeys(str(x) for x in ids if str(x)))
        labels = ids
        if names is not None:
            raw = names.iloc[i]
            labels = [str(raw)] if by == "source" else _items(raw)
            if len(labels) != len(ids):
                labels = ids
        for uid, label in zip(ids, labels, strict=False):
            rows.append({"work": str(wid), "id": uid, "name": label, "share": 1.0 / len(ids)})
    return pd.DataFrame(rows, columns=["work", "id", "name", "share"])


def production(
    works: pd.DataFrame, *, by: str = "author", years: bool = False, id_column: str = "openalex_id"
) -> pd.DataFrame:
    """Return works per author, institution, country or source, whole and fractional.

    Parameters
    ----------
    works
        A works table (``fetch_works``).
    by
        ``author``, ``institution``, ``country`` or ``source``.
    years
        One row per unit and year.
    id_column
        Column with the work ids.

    Returns
    -------
    pandas.DataFrame
        ``id``, ``name``, ``works`` (whole count) and ``fractional`` (each
        work divided equally among its authors, institutions or countries),
        sorted by ``fractional``.

    """
    links = _links(works, by, id_column)
    if years:
        _require(works, ["year"])
        links = links.merge(
            pd.DataFrame({"work": works[id_column].astype(str), "year": works["year"]}), on="work"
        )
    keys = ["id", "year"] if years else ["id"]
    g = links.groupby(keys, dropna=False)
    out = pd.DataFrame(
        {
            "name": g["name"].first(),
            "works": g["work"].nunique(),
            "fractional": g["share"].sum().round(3),
        }
    ).reset_index()
    out = out.sort_values(["fractional", "works"], ascending=False, kind="stable").reset_index(
        drop=True
    )
    return inherit(out, works, f"production(by={by!r})")


def normalised_citations(
    works: pd.DataFrame,
    *,
    by: Sequence[str] = ("field", "year", "type"),
    citations: str = "cited_by_count",
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Return each work's citations divided by the mean of works of the same field, year and type.

    ``ncs`` 1 is the average of its reference set and 2 twice as cited;
    ``percentile`` is its rank within the set and ``top10`` whether it is
    among its 10% most cited. The reference set is the table itself:
    normalise against a broad set (a field and period), not a selection of a
    few authors. For a world reference use ``fwci`` instead.
    """
    keys = list(by)
    _require(works, [id_column, citations, *keys])
    d = works[[id_column, *keys, citations]].copy()
    g = d.groupby(keys, dropna=False)[citations]
    d["expected"] = g.transform("mean")
    d["reference_set"] = g.transform("size")
    d["ncs"] = (d[citations] / d["expected"].where(d["expected"] > 0)).round(3)
    d["percentile"] = (g.rank(pct=True, method="average") * 100).round(1)
    d["top10"] = d["percentile"] > 90
    return inherit(d, works, f"normalised_citations(by={keys})")


def unit_impact(
    works: pd.DataFrame,
    *,
    by: str = "author",
    min_works: int = 1,
    normalise_by: Sequence[str] = ("field", "year", "type"),
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Return the citation impact of each author, institution, country or source.

    Columns: ``works``, ``citations``, ``h_index``, ``mncs`` (mean
    normalised citation score, see :func:`normalised_citations`),
    ``pp_top10`` (share of works in the top 10% of their reference set) and
    ``mean_fwci`` (OpenAlex). Units with fewer than ``min_works`` works are
    left out: impact of a handful of works is mostly noise.
    """
    n = normalised_citations(works, by=normalise_by, id_column=id_column)
    n = n.assign(work=n[id_column].astype(str))
    if "fwci" in works:
        n["fwci"] = works["fwci"].to_numpy()
    else:
        n["fwci"] = np.nan
    units = _links(works, by, id_column).merge(
        n[["work", "cited_by_count", "ncs", "top10", "fwci"]], on="work"
    )
    g = units.groupby("id")
    out = pd.DataFrame(
        {
            "name": g["name"].first(),
            "works": g["work"].nunique(),
            "citations": g["cited_by_count"].sum(),
            "h_index": g["cited_by_count"].apply(h_index),
            "mncs": g["ncs"].mean().round(3),
            "pp_top10": g["top10"].mean().round(3),
            "mean_fwci": g["fwci"].mean().round(3),
        }
    ).reset_index()
    out = out[out["works"] >= min_works]
    out = out.sort_values("citations", ascending=False, kind="stable").reset_index(drop=True)
    return inherit(out, works, f"unit_impact(by={by!r})")
