"""Open access indicators."""

from __future__ import annotations

from typing import Any

import pandas as pd

from .openalex import OpenAlexClient, count_works
from .provenance import inherit, stamp
from .stats import proportion_table

#: OpenAlex open access statuses, from most to least open.
OA_STATUSES = ("diamond", "gold", "hybrid", "green", "bronze", "closed")

#: Statuses that are not counted as open access.
NOT_OPEN = ("closed", "unknown")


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
    out = _finish_counts(counts, share)
    return inherit(out, works, f"oa_breakdown(by={by!r}, share={share})")


def oa_rate(
    works: pd.DataFrame,
    by: str | list[str] | None = None,
    *,
    ci: bool = False,
    level: float = 0.95,
) -> pd.Series | pd.DataFrame | float:
    """Share of works that are open access in any form, among those with a known status.

    With ``ci=True`` returns a table with ``k`` (open works), ``n``,
    ``oa_rate`` and the Wilson confidence interval ``ci_low``/``ci_high``.
    Without it, a number (no ``by``) or a Series (with ``by``).
    """
    _require(works, ["oa_status"] + _as_list(by))
    # Records not found in OpenAlex have no status: they are left out, as in oa_breakdown().
    known = works[works["oa_status"].notna()]
    is_open = ~known["oa_status"].isin(NOT_OPEN)
    if by is None:
        k, n = int(is_open.sum()), len(known)
        if not ci:
            return k / n if n else float("nan")
        out = proportion_table(pd.Series([k], index=["all"]), pd.Series([n], index=["all"]),
                               level, name="oa_rate")
    else:
        grouped = is_open.groupby([known[c] for c in _as_list(by)])
        if not ci:
            return grouped.mean().rename("oa_rate")
        out = proportion_table(grouped.sum(), grouped.size(), level, name="oa_rate")
    return inherit(out, works, f"oa_rate(by={by!r}, level={level})")


def license_breakdown(works: pd.DataFrame, *, share: bool = True) -> pd.Series:
    """Licences of the best open access copy (``None`` becomes ``"no license"``)."""
    _require(works, ["license"])
    licences = works["license"].astype(object).fillna("no license")
    counts = licences.value_counts(normalize=bool(share))  # type: ignore[call-overload]
    return counts.rename("share" if share else "n")


def oa_counts(
    ror: str | list[str] | None = None,
    years: int | tuple[int, int] | None = None,
    *,
    types: str | list[str] | None = None,
    filters: dict[str, Any] | None = None,
    by_year: bool = False,
    share: bool = False,
    exclude_paratext: bool = True,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Open access breakdown straight from OpenAlex, without downloading works.

    Uses OpenAlex ``group_by``: one request in total, or one per year with
    ``by_year=True``. Same shape as :func:`oa_breakdown`. Much cheaper than
    :func:`metascience.fetch_works` for large institutions or countries.
    """
    client = client or OpenAlexClient()
    if by_year:
        if years is None:
            raise ValueError("by_year=True needs years.")
        start, end = (years, years) if isinstance(years, int) else years
        rows = {}
        for year in range(int(start), int(end) + 1):
            rows[year] = count_works(
                "open_access.oa_status", ror, year, types=types, filters=filters,
                exclude_paratext=exclude_paratext, client=client,
            )
        counts = pd.DataFrame(rows).T.fillna(0).astype("int64")
        counts.index.name = "year"
        query = provenance_query(rows[int(start)])
    else:
        series = count_works(
            "open_access.oa_status", ror, years, types=types, filters=filters,
            exclude_paratext=exclude_paratext, client=client,
        )
        counts = series.to_frame().T
        counts.index = pd.Index(["all"])
        query = provenance_query(series)
    out = _finish_counts(counts, share)
    return stamp(out, source="OpenAlex (group_by)", query={**query, "by_year": by_year},
                 retrieved=client.last_retrieved)


def benchmark_oa(
    groups: dict[str, dict[str, Any]],
    years: int | tuple[int, int] | None = None,
    *,
    types: str | list[str] | None = None,
    by_year: bool = False,
    level: float = 0.95,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Compare open access between an institution and reference groups.

    Parameters
    ----------
    groups:
        Label -> arguments for :func:`oa_counts` (``ror`` and/or ``filters``).
        For example::

            {
                "My university": {"ror": "0xxxxxxxx"},
                "Spain": {"filters": {"authorships.institutions.country_code": "ES"}},
                "World": {},
            }

    years, types, by_year:
        Applied to every group.

    Returns
    -------
    pandas.DataFrame
        One row per group (and year): status shares, ``n``, ``oa_rate`` and its
        Wilson interval. Uses only OpenAlex ``group_by`` requests.
    """
    client = client or OpenAlexClient()
    parts = {}
    for label, spec in groups.items():
        spec = dict(spec)
        if not spec and years is None and types is None:
            raise ValueError(f"Group {label!r} needs years or types to bound the query.")
        counts = oa_counts(years=years, types=types, by_year=by_year, client=client,
                           ror=spec.pop("ror", None), filters=spec.pop("filters", None),
                           **spec)
        statuses = [c for c in counts.columns if c != "n"]
        open_cols = [c for c in statuses if c not in NOT_OPEN]
        rate = proportion_table(counts[open_cols].sum(axis=1), counts["n"], level, name="oa_rate")
        shares = counts[statuses].div(counts["n"].where(counts["n"] > 0), axis=0)
        parts[label] = pd.concat([shares, rate[["n", "oa_rate", "ci_low", "ci_high"]]], axis=1)
    out = pd.concat(parts, names=["group"])
    if not by_year:
        out = out.droplevel(1)
    return stamp(out, source="OpenAlex (group_by)",
                 query={"groups": groups, "years": years, "types": types, "by_year": by_year},
                 retrieved=client.last_retrieved)


def provenance_query(obj: pd.Series | pd.DataFrame) -> dict[str, Any]:
    return dict(obj.attrs.get("provenance", {}).get("query", {}))


def _finish_counts(counts: pd.DataFrame, share: bool) -> pd.DataFrame:
    extra = [c for c in counts.columns if c not in OA_STATUSES]
    counts = counts.reindex(columns=[*OA_STATUSES, *extra], fill_value=0)
    counts.columns.name = None
    total = counts.sum(axis=1)
    if share:
        counts = counts.div(total.where(total > 0), axis=0)
    counts["n"] = total
    return counts


def _as_list(by: str | list[str] | None) -> list[str]:
    if by is None:
        return []
    return [by] if isinstance(by, str) else list(by)


def _require(works: pd.DataFrame, columns: list[str]) -> None:
    missing = [c for c in columns if c not in works.columns]
    if missing:
        raise KeyError(f"Missing column(s): {', '.join(missing)}")
