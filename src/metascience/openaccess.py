"""Open access indicators."""

from __future__ import annotations

import pandas as pd

#: OpenAlex open access statuses, from most to least open.
OA_STATUSES = ("diamond", "gold", "hybrid", "green", "bronze", "closed")


def oa_breakdown(
    works: pd.DataFrame, by: str | list[str] | None = None, *, share: bool = True
) -> pd.DataFrame:
    """Count works by open access status.

    Parameters
    ----------
    works:
        Table from :func:`metascience.fetch_works`.
    by:
        Optional column(s) to group by, e.g. ``"year"`` or ``"type"``.
    share:
        Return proportions (0-1) instead of counts.

    Returns
    -------
    pandas.DataFrame
        One column per status in :data:`OA_STATUSES` (plus any other status
        found), an ``n`` column with the total, and one row per group (or a
        single ``all`` row when ``by`` is ``None``).
    """
    _require(works, ["oa_status"] + _as_list(by))
    if works.empty:
        return pd.DataFrame(columns=[*OA_STATUSES, "n"])

    if by is None:
        counts = works["oa_status"].value_counts().to_frame().T
        counts.index = pd.Index(["all"])
    else:
        counts = works.groupby(by)["oa_status"].value_counts().unstack(fill_value=0)

    extra = [c for c in counts.columns if c not in OA_STATUSES]
    counts = counts.reindex(columns=[*OA_STATUSES, *extra], fill_value=0)
    counts.columns.name = None
    total = counts.sum(axis=1)
    if share:
        counts = counts.div(total, axis=0)
    counts["n"] = total
    return counts


def oa_rate(works: pd.DataFrame, by: str | list[str] | None = None) -> pd.Series | float:
    """Share of works that are open access in any form (``oa_status != "closed"``)."""
    _require(works, ["oa_status"] + _as_list(by))
    is_open = works["oa_status"].ne("closed") & works["oa_status"].ne("unknown")
    if by is None:
        return float(is_open.mean()) if len(works) else float("nan")
    return is_open.groupby([works[c] for c in _as_list(by)]).mean().rename("oa_rate")


def license_breakdown(works: pd.DataFrame, *, share: bool = True) -> pd.Series:
    """Licences of the best open access copy (``None`` becomes ``"no license"``)."""
    _require(works, ["license"])
    counts = works["license"].fillna("no license").value_counts(normalize=share)
    return counts.rename("share" if share else "n")


def _as_list(by: str | list[str] | None) -> list[str]:
    if by is None:
        return []
    return [by] if isinstance(by, str) else list(by)


def _require(works: pd.DataFrame, columns: list[str]) -> None:
    missing = [c for c in columns if c not in works.columns]
    if missing:
        raise KeyError(f"Missing column(s): {', '.join(missing)}")
