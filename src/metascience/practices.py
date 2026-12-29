"""Research practice indicators: normalized impact, APCs, collaboration, AI
disclosure, study designs and Sustainable Development Goals.

All functions work on the table from :func:`metascience.fetch_works` and accept
``by=`` to group the results (for example by ``"year"`` or ``"field"``).
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .openaccess import _as_list, _require
from .provenance import inherit
from .stats import wilson_ci


def _groups(works: pd.DataFrame, by: str | list[str] | None) -> Any:
    if by is None:
        return works.assign(_all="all").groupby("_all")
    return works.groupby(by)


def _finish(out: pd.DataFrame, works: pd.DataFrame, by: Any, step: str) -> pd.DataFrame:
    if by is None:
        out.index.name = None
    return inherit(out, works, step)


def _rate(out: pd.DataFrame, k: str, n: str, name: str, level: float) -> None:
    out[name] = out[k] / out[n].where(out[n] > 0)
    out[f"{name}_ci_low"], out[f"{name}_ci_high"] = wilson_ci(out[k], out[n], level)


def impact_summary(
    works: pd.DataFrame, by: str | list[str] | None = None, *, level: float = 0.95
) -> pd.DataFrame:
    """Field-normalized citation impact.

    Columns: ``n``; ``n_with_fwci``; ``mean_fwci`` and ``median_fwci``
    (Field-Weighted Citation Impact, 1 = world average for the same field,
    year and type); ``top_10`` and ``top_1`` (share of works in the top 10%
    and 1% most cited, with Wilson intervals).

    FWCI is very skewed: one highly cited paper can move the mean, so read it
    together with the median and the top-10% share.
    """
    _require(works, ["fwci", "top_10_percent", "top_1_percent"] + _as_list(by))
    data = works.assign(
        _top10=works["top_10_percent"].astype(float).fillna(0).gt(0).astype(int),
        _top1=works["top_1_percent"].astype(float).fillna(0).gt(0).astype(int),
        _known=works["citation_percentile"].notna().astype(int)
        if "citation_percentile" in works else 1,
    )
    out = _groups(data, by).agg(
        n=("fwci", "size"),
        n_with_fwci=("fwci", "count"),
        mean_fwci=("fwci", "mean"),
        median_fwci=("fwci", "median"),
        _top10=("_top10", "sum"),
        _top1=("_top1", "sum"),
        _known=("_known", "sum"),
    )
    _rate(out, "_top10", "_known", "top_10", level)
    _rate(out, "_top1", "_known", "top_1", level)
    out = out.drop(columns=["_top10", "_top1", "_known"])
    return _finish(out, works, by, f"impact_summary(by={by!r})")


def apc_summary(works: pd.DataFrame, by: str | list[str] | None = None) -> pd.DataFrame:
    """Article processing charges (APCs), in US dollars.

    ``apc_list_usd`` is the journal's list price; ``apc_paid_usd`` is
    OpenAlex's best estimate of what was paid (list price unless a better
    source is known). Waivers, discounts and transformative agreements are
    not visible, so totals are upper-bound *estimates*, not actual spending.

    Columns: ``n``, ``n_with_apc``, ``share_with_apc``,
    ``estimated_total_usd``, ``mean_apc_usd``, ``median_apc_usd``.
    """
    _require(works, ["apc_paid_usd"] + _as_list(by))
    out = _groups(works, by).agg(
        n=("apc_paid_usd", "size"),
        n_with_apc=("apc_paid_usd", "count"),
        estimated_total_usd=("apc_paid_usd", "sum"),
        mean_apc_usd=("apc_paid_usd", "mean"),
        median_apc_usd=("apc_paid_usd", "median"),
    )
    out.insert(2, "share_with_apc", out["n_with_apc"] / out["n"])
    return _finish(out, works, by, f"apc_summary(by={by!r})")


def collaboration_summary(
    works: pd.DataFrame, by: str | list[str] | None = None, *, level: float = 0.95
) -> pd.DataFrame:
    """Collaboration patterns.

    Columns: ``n``; ``international`` (share with authors from more than one
    country, with Wilson interval); ``multi_institution`` (more than one
    institution); ``single_author``; ``mean_authors`` and ``median_authors``.
    """
    _require(works, ["n_countries", "n_institutions", "n_authors"] + _as_list(by))
    data = works.assign(
        _intl=works["n_countries"].fillna(0).gt(1).astype(int),
        _multi=works["n_institutions"].fillna(0).gt(1).astype(int),
        _single=works["n_authors"].fillna(0).eq(1).astype(int),
        _authors=works["n_authors"].astype("Float64"),
    )
    out = _groups(data, by).agg(
        n=("_intl", "size"),
        _intl=("_intl", "sum"),
        _multi=("_multi", "sum"),
        _single=("_single", "sum"),
        mean_authors=("_authors", "mean"),
        median_authors=("_authors", "median"),
    )
    _rate(out, "_intl", "n", "international", level)
    out["multi_institution"] = out["_multi"] / out["n"]
    out["single_author"] = out["_single"] / out["n"]
    out = out[["n", "international", "international_ci_low", "international_ci_high",
               "multi_institution", "single_author", "mean_authors", "median_authors"]]
    return _finish(out, works, by, f"collaboration_summary(by={by!r})")


def ai_disclosure_rate(
    works: pd.DataFrame, by: str | list[str] | None = None, *, level: float = 0.95
) -> pd.DataFrame:
    """Share of works whose text declares the use of AI tools.

    Based on OpenAlex's ``has_ai_disclosure``, detected from the full text when
    available. Works without full text in OpenAlex cannot be flagged, so the
    rate is a lower bound.
    """
    _require(works, ["has_ai_disclosure"] + _as_list(by))
    data = works.assign(_ai=works["has_ai_disclosure"].eq(True).fillna(False).astype(int))
    out = _groups(data, by).agg(n=("_ai", "size"), with_ai_disclosure=("_ai", "sum"))
    _rate(out, "with_ai_disclosure", "n", "ai_disclosure_rate", level)
    return _finish(out, works, by, f"ai_disclosure_rate(by={by!r})")


def list_breakdown(
    works: pd.DataFrame, column: str, *, top: int | None = 20, share: bool = True
) -> pd.Series:
    """Count works per value of a list column.

    Works with ``study_designs``, ``sdgs``, ``countries``, ``institution_ids``
    and ``author_ids``. A work can count for several values, so shares can add
    up to more than 1. ``share`` divides by the number of works.
    """
    _require(works, [column])
    counts = works[column].explode().dropna().value_counts()
    if top is not None:
        counts = counts.head(top)
    if share:
        shares = counts / len(works) if len(works) else counts.astype(float)
        return inherit(shares.rename("share"), works, f"list_breakdown({column!r})")
    return inherit(counts.rename("share" if share else "n"), works,
                   f"list_breakdown({column!r})")


def topic_breakdown(works: pd.DataFrame, level: str = "field", *,
                    share: bool = True) -> pd.Series:
    """Distribution of works by OpenAlex topic level: ``domain``, ``field``,
    ``subfield`` or ``topic``."""
    if level not in ("domain", "field", "subfield", "topic"):
        raise ValueError("level must be domain, field, subfield or topic")
    _require(works, [level])
    counts = works[level].astype(object).fillna("unknown").value_counts(normalize=bool(share))  # type: ignore[call-overload]
    return inherit(counts.rename("share" if share else "n"), works,
                   f"topic_breakdown({level!r})")
