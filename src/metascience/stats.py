"""Small statistical helpers for proportions."""

from __future__ import annotations

from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd


def wilson_ci(k: Any, n: Any, level: float = 0.95) -> tuple[Any, Any]:
    """Wilson score interval for a proportion ``k / n``.

    Works on scalars, arrays and :class:`pandas.Series`. Where ``n`` is 0 the
    bounds are ``NaN``. The Wilson interval behaves well for small samples and
    for proportions close to 0 or 1 (such as retraction rates), unlike the
    usual normal approximation.

    Returns
    -------
    tuple
        ``(low, high)``, with the same shape as the inputs.
    """
    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")
    z = NormalDist().inv_cdf(0.5 + level / 2)
    k_arr = np.asarray(k, dtype=float)
    n_arr = np.asarray(n, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k_arr / n_arr
        denom = 1 + z**2 / n_arr
        centre = (p + z**2 / (2 * n_arr)) / denom
        half = z * np.sqrt(p * (1 - p) / n_arr + z**2 / (4 * n_arr**2)) / denom
        low = np.where(n_arr > 0, np.clip(centre - half, 0, 1), np.nan)
        high = np.where(n_arr > 0, np.clip(centre + half, 0, 1), np.nan)
    if isinstance(k, pd.Series) or isinstance(n, pd.Series):
        index = k.index if isinstance(k, pd.Series) else n.index
        return pd.Series(low, index=index), pd.Series(high, index=index)
    if low.ndim == 0:
        return float(low), float(high)
    return low, high


def proportion_table(k: Any, n: Any, level: float = 0.95, name: str = "rate") -> pd.DataFrame:
    """Table with ``k``, ``n``, the proportion and its Wilson interval."""
    k = pd.Series(k) if not isinstance(k, pd.Series) else k
    n = pd.Series(n, index=k.index) if not isinstance(n, pd.Series) else n
    low, high = wilson_ci(k, n, level)
    with np.errstate(divide="ignore", invalid="ignore"):
        rate = k.astype(float) / n.where(n > 0)
    return pd.DataFrame(
        {"k": k, "n": n, name: rate, "ci_low": low, "ci_high": high}, index=k.index
    )
