"""Performance statistics and overfitting-aware significance tests.

References:
- Bailey & Lopez de Prado (2012) Probabilistic Sharpe Ratio; (2014) Deflated Sharpe Ratio.
- Bailey, Borwein, Lopez de Prado, Zhu (2017) Probability of Backtest Overfitting via CSCV.
- Politis & Romano (1994) stationary bootstrap.
- White (2000) Reality Check; Hansen (2005) Superior Predictive Ability (studentized, consistent).
"""
from __future__ import annotations

import itertools
import math

import numpy as np
import pandas as pd
from scipy import stats as st

ANN = 252
EULER = 0.5772156649015329


# ------------------------------------------------------------ basic metrics
def _equity_with_start(x: np.ndarray) -> np.ndarray:
    """Equity curve that starts at initial capital 1.0 (so a first-period loss counts)."""
    return np.concatenate([[1.0], np.cumprod(1 + np.clip(x, -1, None))])


def max_drawdown(r) -> float:
    x = np.asarray(pd.Series(r).dropna().values, dtype=float)
    if len(x) == 0:
        return 0.0
    eq = _equity_with_start(x)
    return float((eq / np.maximum.accumulate(eq) - 1).min())


def drawdown_stats(r: pd.Series) -> dict:
    """Max drawdown, longest drawdown duration and share of time under water (bars), from initial capital."""
    x = np.asarray(pd.Series(r).dropna().values, dtype=float)
    if len(x) == 0:
        return {"max_dd": 0.0, "max_dd_duration": 0, "time_under_water": 0.0}
    eq = _equity_with_start(x)
    under = eq < np.maximum.accumulate(eq) - 1e-15
    longest = cur = 0
    for u in under:
        cur = cur + 1 if u else 0
        longest = max(longest, cur)
    return {"max_dd": max_drawdown(x), "max_dd_duration": int(longest), "time_under_water": float(under[1:].mean())}


def metrics(r: pd.Series, trades: pd.Series | None = None, periods: int = ANN) -> dict:
    r = r.dropna()
    n = len(r)
    if n < 2 or not r.std() > 1e-12:
        return {"n_obs": n, "cagr": 0.0, "monthly": 0.0, "sharpe": 0.0, "sortino": 0.0,
                "calmar": 0.0, "max_dd": 0.0, "vol": 0.0, "profit_factor": float("nan"),
                "expectancy": float("nan"), "n_trades": 0, "win_rate": float("nan"),
                "skew": 0.0, "kurt": 3.0}
    eq = (1 + r.clip(lower=-1)).cumprod()
    years = n / periods
    cagr = eq.iloc[-1] ** (1 / years) - 1 if eq.iloc[-1] > 0 else -1.0
    dd = max_drawdown(r)
    down = r[r < 0].std() * math.sqrt(periods)
    sharpe = r.mean() / r.std() * math.sqrt(periods)
    out = {
        "n_obs": n,
        "cagr": float(cagr),
        "monthly": float((1 + cagr) ** (1 / 12) - 1) if cagr > -1 else -1.0,
        "sharpe": float(sharpe),
        "sortino": float(r.mean() * periods / down) if down > 0 else float("nan"),
        "calmar": float(cagr / abs(dd)) if dd < 0 else float("nan"),
        "max_dd": float(dd),
        "vol": float(r.std() * math.sqrt(periods)),
        "skew": float(st.skew(r)),
        "kurt": float(st.kurtosis(r, fisher=False)),
    }
    if trades is not None and len(trades):
        g, l_ = trades[trades > 0].sum(), -trades[trades < 0].sum()
        out.update(n_trades=int(len(trades)), win_rate=float((trades > 0).mean()),
                   expectancy=float(trades.mean()), profit_factor=float(g / l_) if l_ > 0 else float("inf"))
    else:
        out.update(n_trades=0, win_rate=float("nan"), expectancy=float("nan"), profit_factor=float("nan"))
    return out


# ------------------------------------------------------- Sharpe inference
def psr(r: pd.Series, sr_benchmark: float = 0.0) -> float:
    """Probabilistic Sharpe Ratio: P(true per-period SR > benchmark), adjusting for skew/kurtosis."""
    r = r.dropna()
    n = len(r)
    if n < 10 or not r.std() > 1e-12:
        return 0.0
    sr = r.mean() / r.std()
    g3, g4 = st.skew(r), st.kurtosis(r, fisher=False)
    denom = math.sqrt(max(1 - g3 * sr + (g4 - 1) / 4 * sr**2, 1e-12))
    return float(st.norm.cdf((sr - sr_benchmark) * math.sqrt(n - 1) / denom))


def expected_max_sr(n_trials: int, sr_var: float) -> float:
    """Expected maximum per-period SR among n_trials skill-less strategies."""
    if n_trials <= 1:
        return 0.0
    z1 = st.norm.ppf(1 - 1 / n_trials)
    z2 = st.norm.ppf(1 - 1 / (n_trials * math.e))
    return math.sqrt(max(sr_var, 1e-12)) * ((1 - EULER) * z1 + EULER * z2)


def dsr(r: pd.Series, n_trials: int, sr_var: float | None = None) -> float:
    """Deflated Sharpe Ratio. sr_var = variance of per-period SRs across all trials
    (if unknown, use the conservative 1/n proxy for the null)."""
    n = len(r.dropna())
    if sr_var is None or not np.isfinite(sr_var) or sr_var <= 0:
        sr_var = 1.0 / max(n, 1)
    return psr(r, expected_max_sr(n_trials, sr_var))


# --------------------------------------------------------------- bootstrap
def stationary_bootstrap_idx(n: int, mean_block: float, rng: np.random.Generator,
                             out_len: int | None = None) -> np.ndarray:
    """Politis-Romano stationary bootstrap indices into a source sample of length n (always in
    [0, n)), for an output path of length out_len (default n; may exceed n)."""
    if n <= 0:
        raise ValueError("empty sample")
    m = n if out_len is None else int(out_len)
    p = 1.0 / max(mean_block, 1.0)
    idx = np.empty(m, dtype=int)
    if m == 0:
        return idx
    idx[0] = rng.integers(n)
    jumps = rng.random(m) < p
    starts = rng.integers(0, n, m)
    for t in range(1, m):
        idx[t] = starts[t] if jumps[t] else (idx[t - 1] + 1) % n
    return idx


def bootstrap(r: pd.Series, n_boot: int = 1000, block: float = 20, seed: int = 0,
              horizon: int | None = None, periods: int = ANN) -> dict:
    """Block-bootstrap distributions of CAGR, Sharpe, max drawdown and loss probabilities."""
    x = np.clip(pd.Series(r).dropna().values.astype(float), -1, None)
    n = len(x)
    nan = float("nan")
    if n < 2:
        return {"cagr_p05": nan, "cagr_p50": nan, "cagr_p95": nan, "sharpe_p05": nan, "sharpe_p50": nan,
                "maxdd_p50": nan, "maxdd_p95": nan, "p_drawdown_50": nan, "p_capital_impaired_50": nan,
                "p_loss": nan, "status": "insufficient_data", "n_obs": n}
    h = int(horizon or n)
    rng = np.random.default_rng(seed)
    cagr, sharpe, mdd, ruin50, impair50, loss = [], [], [], [], [], []
    for _ in range(n_boot):
        s = x[stationary_bootstrap_idx(n, block, rng, out_len=h)]
        eq = _equity_with_start(s)
        cagr.append(eq[-1] ** (periods / h) - 1 if eq[-1] > 0 else -1)
        sd = s.std()
        sharpe.append(s.mean() / sd * math.sqrt(periods) if sd > 0 else 0.0)
        dd = (eq / np.maximum.accumulate(eq) - 1).min()
        mdd.append(dd)
        ruin50.append(dd <= -0.5)
        impair50.append(eq.min() <= 0.5)       # equity below 50% of INITIAL capital
        loss.append(eq[-1] < 1)
    q = lambda a, p: float(np.quantile(a, p))  # noqa: E731
    return {
        "cagr_p05": q(cagr, 0.05), "cagr_p50": q(cagr, 0.5), "cagr_p95": q(cagr, 0.95),
        "sharpe_p05": q(sharpe, 0.05), "sharpe_p50": q(sharpe, 0.5),
        "maxdd_p50": q(mdd, 0.5), "maxdd_p95": q(mdd, 0.05),
        "p_drawdown_50": float(np.mean(ruin50)), "p_capital_impaired_50": float(np.mean(impair50)),
        "p_loss": float(np.mean(loss)), "status": "ok", "n_obs": n, "horizon": h,
    }


def risk_of_ruin(r: pd.Series, years: float = 1.0, threshold: float = 0.5, n_boot: int = 2000,
                 leverage: float = 1.0, periods: int = ANN, block: float = 20, seed: int = 1) -> dict:
    """Block-bootstrap probabilities over `years` (horizon = years x periods bars):
    p_drawdown_breach: P(peak-to-trough drawdown deeper than `threshold`);
    p_capital_impairment: P(equity falls below (1 - threshold) of INITIAL capital);
    p_wipeout: P(equity reaches zero). Levered bar returns below -100% are floored at -100%
    (the account is liquidated). None of these is a literal bankruptcy probability for an
    account that can be topped up or that stops trading earlier."""
    x = np.asarray(pd.Series(r).dropna().values, dtype=float) * leverage
    n = len(x)
    if n < 2:
        return {"status": "insufficient_data"}
    x = np.clip(x, -1, None)
    h = max(int(round(years * periods)), 1)
    rng = np.random.default_rng(seed)
    dd_b = imp = wipe = 0
    for _ in range(n_boot):
        eq = _equity_with_start(x[stationary_bootstrap_idx(n, block, rng, out_len=h)])
        dd_b += (eq / np.maximum.accumulate(eq) - 1).min() <= -threshold
        imp += eq.min() <= 1 - threshold
        wipe += eq.min() <= 0
    return {"status": "ok", "threshold": threshold, "years": years, "horizon_bars": h, "leverage": leverage,
            "p_drawdown_breach": dd_b / n_boot, "p_capital_impairment": imp / n_boot, "p_wipeout": wipe / n_boot}


# ----------------------------------------------------- multiple testing
def pbo_cscv(trial_returns: pd.DataFrame, n_splits: int = 10) -> dict:
    """Probability of Backtest Overfitting via combinatorially symmetric cross-validation.
    trial_returns: columns = all parameterizations tried on the SAME period."""
    M = trial_returns.dropna(how="all").fillna(0).values
    T, N = M.shape
    if N < 2 or T < n_splits * 10:
        return {"pbo": float("nan"), "n_combos": 0}
    S = n_splits - n_splits % 2
    blocks = np.array_split(np.arange(T), S)
    logits = []
    combos = list(itertools.combinations(range(S), S // 2))
    if len(combos) > 300:
        rng = np.random.default_rng(0)
        combos = [combos[i] for i in rng.choice(len(combos), 300, replace=False)]
    for c in combos:
        is_idx = np.concatenate([blocks[i] for i in c])
        oos_idx = np.concatenate([blocks[i] for i in range(S) if i not in c])
        sr = lambda a: a.mean(0) / np.where(a.std(0) == 0, np.nan, a.std(0))  # noqa: E731
        is_sr, oos_sr = sr(M[is_idx]), sr(M[oos_idx])
        if not np.isfinite(is_sr).any():
            continue          # no configuration traded in this in-sample half
        best = np.nanargmax(is_sr)
        rank = st.rankdata(np.nan_to_num(oos_sr, nan=-1e9))[best] / (N + 1)
        logits.append(math.log(rank / (1 - rank)))
    logits = np.array(logits)
    if len(logits) == 0:
        return {"pbo": float("nan"), "n_combos": 0}
    return {"pbo": float((logits <= 0).mean()), "n_combos": len(logits),
            "logit_median": float(np.median(logits))}


def spa_test(excess: pd.DataFrame, n_boot: int = 1000, block: float = 20, seed: int = 0) -> dict:
    """Hansen's SPA (consistent) and White's Reality Check p-values.
    excess: columns = strategies' returns minus benchmark returns (loss differentials, sign flipped).
    H0: no strategy beats the benchmark."""
    X = excess.dropna(how="all").fillna(0).values
    T, K = X.shape
    if T < 50 or K == 0:
        return {"spa_p": float("nan"), "rc_p": float("nan")}
    rng = np.random.default_rng(seed)
    mu = X.mean(0)
    sd = X.std(0, ddof=1)
    sd[sd == 0] = 1e-12
    omega = sd / math.sqrt(T)
    t_rc = np.max(math.sqrt(T) * mu)
    t_spa = max(np.max(math.sqrt(T) * mu / sd), 0)
    thresh = -np.sqrt(2 * math.log(math.log(T))) * omega  # consistent SPA recentering
    g_c = np.where(mu >= thresh, mu, 0.0)  # Hansen's g_c: keep clearly-bad strategies' negative means
    rc_null, spa_null = [], []
    for _ in range(n_boot):
        idx = stationary_bootstrap_idx(T, block, rng)
        mb = X[idx].mean(0)
        rc_null.append(np.max(math.sqrt(T) * (mb - mu)))
        spa_null.append(max(np.max(math.sqrt(T) * (mb - g_c) / sd), 0))
    return {"rc_p": float(np.mean(np.array(rc_null) >= t_rc)),
            "spa_p": float(np.mean(np.array(spa_null) >= t_spa))}


def drawdown_table(r: pd.Series, top: int = 5) -> pd.DataFrame:
    rr = r.dropna()
    eq = pd.Series(_equity_with_start(rr.values), index=[rr.index[0] - pd.Timedelta(days=1)] + list(rr.index)) \
        if len(rr) else pd.Series(dtype=float)
    dd = eq / eq.cummax() - 1
    rows, in_dd, start = [], False, None
    for t, v in dd.items():
        if v < 0 and not in_dd:
            in_dd, start = True, t
        elif v == 0 and in_dd:
            seg = dd.loc[start:t]
            rows.append((start, seg.idxmin(), t, seg.min()))
            in_dd = False
    if in_dd:
        seg = dd.loc[start:]
        rows.append((start, seg.idxmin(), None, seg.min()))
    df = pd.DataFrame(rows, columns=["start", "trough", "recovery", "depth"])
    return df.sort_values("depth").head(top)
