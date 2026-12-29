"""Validation of detectors: how often they are right, and on what data.

A detector is useful only with known error rates. :func:`evaluate_detector`
compares its flags with a reference (retracted papers, cases confirmed by
integrity investigators, a sample read by people) and reports precision,
recall, specificity, F1 and the Matthews correlation, with Wilson intervals.
:func:`matched_controls` draws comparison works from the same journals and
years as the cases, and :func:`retraction_benchmark` builds a labelled set of
retracted works and controls. Report these numbers with the detector's
settings and the reference's limits: retracted papers are a biased sample of
problematic ones.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

import numpy as np
import pandas as pd

from .openaccess import _require
from .provenance import inherit
from .stats import wilson_ci

__all__ = ["evaluate_detector", "matched_controls", "retraction_benchmark"]


def evaluate_detector(
    flagged: Iterable[str] | pd.Series,
    truth: pd.Series | dict[str, bool],
    *,
    universe: Iterable[str] | None = None,
    level: float = 0.95,
) -> pd.DataFrame:
    """Compare a detector's flags with a reference.

    Parameters
    ----------
    flagged
        Ids the detector flagged, or a boolean Series indexed by id.
    truth
        Boolean Series (or mapping) indexed by id: whether each is a true
        case, such as the ``label`` of :func:`retraction_benchmark`.
    universe
        Ids to evaluate (by default those of ``truth``).
    level
        Confidence level of the intervals.

    Returns
    -------
    pandas.DataFrame
        One row per measure (``precision``, ``recall``, ``specificity``,
        ``prevalence``, ``f1``, ``mcc``) with ``value``, ``low``, ``high``,
        ``numerator`` and ``denominator``; the confusion counts are in
        ``.attrs["confusion"]``.

    Examples
    --------
    >>> r = evaluate_detector(["a", "b"], {"a": True, "b": False, "c": True})
    >>> float(r.set_index("measure").loc["recall", "value"])
    0.5

    """
    t = pd.Series(truth, dtype=bool)
    ids = list(universe) if universe is not None else list(t.index)
    if isinstance(flagged, pd.Series) and flagged.dtype == bool:
        f = set(flagged[flagged].index)
    else:
        f = set(flagged)
    y = t.reindex(ids).fillna(False).to_numpy(bool)
    p = np.array([i in f for i in ids], dtype=bool)
    tp, fp = int((p & y).sum()), int((p & ~y).sum())
    fn, tn = int((~p & y).sum()), int((~p & ~y).sum())
    rows = []
    for name, k, n in (
        ("precision", tp, tp + fp),
        ("recall", tp, tp + fn),
        ("specificity", tn, tn + fp),
        ("prevalence", tp + fn, len(ids)),
    ):
        lo, hi = wilson_ci(k, n, level)
        rows.append(
            {
                "measure": name,
                "value": round(k / n, 3) if n else np.nan,
                "low": round(lo, 3),
                "high": round(hi, 3),
                "numerator": k,
                "denominator": n,
            }
        )
    prec = tp / (tp + fp) if tp + fp else np.nan
    rec = tp / (tp + fn) if tp + fn else np.nan
    f1 = (
        2 * prec * rec / (prec + rec)
        if np.isfinite(prec) and np.isfinite(rec) and prec + rec
        else 0.0
    )
    den = np.sqrt(float((tp + fp) * (tp + fn) * (tn + fp) * (tn + fn)))
    mcc = (tp * tn - fp * fn) / den if den else np.nan
    for name, value in (("f1", f1), ("mcc", mcc)):
        rows.append(
            {
                "measure": name,
                "value": round(float(value), 3) if np.isfinite(value) else np.nan,
                "low": np.nan,
                "high": np.nan,
                "numerator": np.nan,
                "denominator": np.nan,
            }
        )
    out = pd.DataFrame(rows)
    out.attrs["confusion"] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn}
    return out


def matched_controls(
    cases: pd.DataFrame,
    pool: pd.DataFrame,
    *,
    by: Sequence[str] = ("source_id", "year"),
    ratio: int = 3,
    seed: int = 1,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Draw ``ratio`` control works per case from ``pool``, matched on ``by``.

    By default controls come from the same journal and year as each case.

    Cases are never drawn as controls, and no control is drawn twice.
    Returns the controls with ``matched_to`` (the case's id); strata with
    too few candidates give fewer controls, counted in
    ``.attrs["shortfall"]``. The same ``seed`` gives the same controls.
    """
    keys = list(by)
    _require(cases, [id_column, *keys])
    _require(pool, [id_column, *keys])
    rng = np.random.default_rng(seed)
    case_ids = set(cases[id_column])
    candidates = pool[~pool[id_column].isin(case_ids)].drop_duplicates(id_column)
    groups = {
        (k if isinstance(k, tuple) else (k,)): g for k, g in candidates.groupby(keys, dropna=False)
    }
    used: set[str] = set()
    rows = []
    short = 0
    for _, c in cases.iterrows():
        g = groups.get(tuple(c[k] for k in keys))
        if g is None:
            short += ratio
            continue
        avail = g[~g[id_column].isin(used)]
        take = min(ratio, len(avail))
        short += ratio - take
        if take:
            pick = avail.iloc[rng.choice(len(avail), size=take, replace=False)]
            used |= set(pick[id_column])
            rows.append(pick.assign(matched_to=c[id_column]))
    out = pd.concat(rows, ignore_index=True) if rows else pool.head(0).assign(matched_to=None)
    out = inherit(out, pool, f"matched_controls(by={keys}, ratio={ratio}, seed={seed})")
    out.attrs["shortfall"] = short
    return out


def retraction_benchmark(
    works: pd.DataFrame,
    retracted: Iterable[str] | None = None,
    *,
    ratio: int = 3,
    by: Sequence[str] = ("source_id", "year"),
    seed: int = 1,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Return a labelled set: retracted works and matched non-retracted controls.

    Retracted works are those in ``retracted`` (ids, for instance from
    :func:`metascience.match_retractions`) or, by default, those with
    ``is_retracted``. Returns ``openalex_id``, ``label`` (True for
    retracted) and ``matched_to``; use ``label`` as ``truth`` in
    :func:`evaluate_detector` with the detector's flags on the same works.
    """
    if retracted is None:
        _require(works, ["is_retracted"])
        is_case = works["is_retracted"].eq(True).fillna(False).astype(bool)
    else:
        is_case = works[id_column].isin(set(retracted))
    cases, pool = works[is_case], works[~is_case]
    ctrl = matched_controls(cases, pool, by=by, ratio=ratio, seed=seed, id_column=id_column)
    out = pd.concat(
        [
            pd.DataFrame(
                {id_column: cases[id_column], "label": True, "matched_to": cases[id_column]}
            ),
            pd.DataFrame(
                {id_column: ctrl[id_column], "label": False, "matched_to": ctrl["matched_to"]}
            ),
        ],
        ignore_index=True,
    )
    out = inherit(out, works, f"retraction_benchmark(ratio={ratio}, seed={seed})")
    out.attrs["shortfall"] = ctrl.attrs.get("shortfall", 0)
    return out
