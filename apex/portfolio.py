"""Strategy-level portfolio construction, evaluated walk-forward (weights use past returns only)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage, leaves_list
from scipy.optimize import minimize
from scipy.spatial.distance import squareform

from . import stats


def _inv_vol(R):
    v = R.std().replace(0, np.nan)
    w = (1 / v).fillna(0)
    return w / w.sum()


def _hrp(R):
    cov, corr = R.cov(), R.corr().fillna(0)
    dist = np.sqrt(((1 - corr) / 2).clip(lower=0))
    order = leaves_list(linkage(squareform(dist.values, checks=False), "single"))
    items = [list(R.columns[order])]
    w = pd.Series(1.0, index=R.columns)
    while items:
        items = [i[j:k] for i in items for j, k in ((0, len(i) // 2), (len(i) // 2, len(i))) if len(i) > 1]
        for a, b in zip(items[::2], items[1::2]):
            va = _cluster_var(cov, a)
            vb = _cluster_var(cov, b)
            alpha = 1 - va / (va + vb) if va + vb > 0 else 0.5
            w[a] *= alpha
            w[b] *= 1 - alpha
    return w / w.sum()


def _cluster_var(cov, items):
    c = cov.loc[items, items]
    iv = 1 / np.diag(c)
    iv /= iv.sum()
    return float(iv @ c.values @ iv)


def _min_var(R, max_w=0.5):
    cov = R.cov().values
    n = cov.shape[0]
    cons = ({"type": "eq", "fun": lambda w: w.sum() - 1},)
    res = minimize(lambda w: w @ cov @ w, np.ones(n) / n, bounds=[(0, max_w)] * n, constraints=cons)
    return pd.Series(res.x, index=R.columns)


def _kelly(R, fraction=0.25, max_lev=1.0):
    """Fractional Kelly on strategy streams (simulation only): w = f * Sigma^-1 mu, capped."""
    mu, cov = R.mean().values, R.cov().values + np.eye(R.shape[1]) * 1e-8
    w = fraction * np.linalg.solve(cov, mu)
    w = np.clip(w, 0, None)
    if w.sum() > max_lev:
        w = w / w.sum() * max_lev
    return pd.Series(w, index=R.columns)


METHODS = {"equal": lambda R: pd.Series(1 / R.shape[1], index=R.columns), "inverse_vol": _inv_vol,
           "hrp": _hrp, "min_var": _min_var, "kelly_quarter": _kelly}


def walk_forward_allocation(streams: dict[str, pd.Series], method: str, lookback=252, rebalance=21,
                            vol_target: float | None = None) -> pd.Series:
    R = pd.DataFrame(streams).dropna(how="all").fillna(0)
    R = R.loc[:, R.std() > 0]  # drop streams that never traded
    if R.shape[1] == 0 or len(R) <= lookback:
        return pd.Series(dtype=float)
    alloc = pd.DataFrame(np.nan, index=R.index, columns=R.columns)
    for i in range(lookback, len(R), rebalance):
        hist = R.iloc[i - lookback:i]
        w = METHODS[method](hist) if R.shape[1] > 1 else pd.Series(1.0, index=R.columns)
        if vol_target:
            pv = float(np.sqrt(w @ hist.cov().values @ w) * np.sqrt(252))
            w = w * min(vol_target / pv, 1.0) if pv > 0 else w
        alloc.iloc[i] = w.values
    alloc = alloc.ffill().shift(1)  # decided at close i, applied from i+1
    return (R * alloc).sum(axis=1).iloc[lookback + 1:]


def study(streams: dict[str, pd.Series]) -> dict:
    out = {}
    for m in METHODS:
        for vt in (None, 0.15):
            r = walk_forward_allocation(streams, m, vol_target=vt)
            if len(r) > 252:
                k = m + ("_vt15" if vt else "")
                out[k] = stats.metrics(r) | {"p_dd50_1y": stats.bootstrap(r, 300, horizon=252)["p_drawdown_50"]}
    if len(streams) > 1:
        out["_correlation"] = pd.DataFrame(streams).corr().round(2).to_dict()
    return out
