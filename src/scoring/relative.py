"""Peer-relative scoring.

Methodology
-----------
1. For each metric, compute the peer-group z-score: z = (x - mean) / std.
2. For metrics where "lower number = more attractive" (EV/EBITDA, P/FCF,
   net debt/EBITDA), flip the sign so positive z always means "more attractive".
3. Combine value-metric z-scores into a Value composite with configurable
   weights. Combine credit-metric z-scores into a separate Credit composite
   so a reviewer can ask "is this cheap because it's levered?" without
   conflating the signals.
4. Bucket the Value composite into Cheap / Fair / Rich terciles.

NaNs are skipped in the mean/std calc, so a missing field on one ticker
gives that ticker a NaN z (rather than poisoning the whole panel). The
weighted-mean combiner renormalizes per row over the non-NaN entries, so
a ticker with one missing metric still gets a composite.
"""
from typing import Mapping

import numpy as np
import pandas as pd


_LOWER_IS_BETTER = {"ev_ebitda", "p_fcf", "net_debt_ebitda"}


def zscore(series: pd.Series, lower_is_better: bool) -> pd.Series:
    """Peer-relative z-score; positive z always means 'more attractive'."""
    mean = series.mean(skipna=True)
    std = series.std(skipna=True, ddof=0)
    if std == 0 or pd.isna(std):
        return pd.Series(0.0, index=series.index)
    z = (series - mean) / std
    return -z if lower_is_better else z


def compute_zscores(metrics: pd.DataFrame) -> pd.DataFrame:
    """Rows = tickers, columns = metric names. Returns same-shape z-scores."""
    z = pd.DataFrame(index=metrics.index)
    for col in metrics.columns:
        z[col] = zscore(metrics[col], lower_is_better=col in _LOWER_IS_BETTER)
    return z


def weighted_mean(z: pd.DataFrame, weights: Mapping[str, float]) -> pd.Series:
    """Row-wise weighted mean over the columns named in `weights`.

    Per-row weight is renormalized over the non-NaN entries so a single
    missing metric doesn't drag the whole composite to NaN.
    """
    cols = [c for c in weights if c in z.columns]
    if not cols:
        return pd.Series(np.nan, index=z.index)
    w = np.array([weights[c] for c in cols], dtype=float)
    Z = z[cols].to_numpy(dtype=float)
    mask = ~np.isnan(Z)
    weighted = np.where(mask, Z * w, 0.0).sum(axis=1)
    norm = np.where(mask, w, 0.0).sum(axis=1)
    out = np.divide(
        weighted, norm,
        out=np.full_like(weighted, np.nan, dtype=float),
        where=norm > 0,
    )
    return pd.Series(out, index=z.index)


def bucket(z: pd.Series, labels=("Rich", "Fair", "Cheap")) -> pd.Series:
    """Tercile bucket on the composite. Higher z = more attractive = Cheap."""
    valid = z.dropna()
    if len(valid) < 3:
        return pd.Series("—", index=z.index)
    try:
        cats = pd.qcut(valid, q=3, labels=labels, duplicates="drop")
    except ValueError:
        return pd.Series("—", index=z.index)
    return cats.reindex(z.index).astype(object).fillna("—")
