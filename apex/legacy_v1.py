"""FROZEN engine v1 (v0.3.0) backtest and statistics, kept only to reproduce audit findings.
Do not use for research. See docs/INDEPENDENT_AUDIT.md."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import Panel


@dataclass
class CostModel:
    """Per-side costs in basis points of traded notional.

    half_spread_bps: half the quoted spread (crossing cost).
    impact_coef: square-root market impact, bps per sqrt(participation %).
    commission_bps: explicit fees (0 at Robinhood for stocks; crypto spread is in half_spread).
    max_participation: cap on trade size as a fraction of 20-day dollar volume.
    """
    half_spread_bps: float = 2.0
    impact_coef: float = 10.0
    commission_bps: float = 0.0
    max_participation: float = 0.01
    capital: float = 10_000.0
    short_borrow_bps_yr: float = 50.0

    @classmethod
    def for_asset(cls, kind: str, capital: float = 10_000.0) -> "CostModel":
        presets = {
            "etf": cls(half_spread_bps=1.0, impact_coef=5.0, capital=capital),
            "stock": cls(half_spread_bps=3.0, impact_coef=10.0, capital=capital),
            "smallcap": cls(half_spread_bps=15.0, impact_coef=30.0, capital=capital),
            # Robinhood crypto has no commission; its spread markup is roughly 0.3-0.6%
            "crypto": cls(half_spread_bps=25.0, impact_coef=10.0, capital=capital),
        }
        return presets[kind]

    def cost_rate(self, turnover: pd.DataFrame, dollar_volume: pd.DataFrame | None) -> pd.DataFrame:
        bps = self.half_spread_bps + self.commission_bps
        if dollar_volume is not None and self.impact_coef:
            notional = turnover * self.capital
            part = (notional / dollar_volume.reindex_like(turnover)).fillna(0).clip(lower=0)
            bps = bps + self.impact_coef * np.sqrt(part * 100)
        return turnover * bps / 1e4


@dataclass
class Result:
    name: str
    returns: pd.Series            # daily net returns
    gross: pd.Series
    weights: pd.DataFrame         # held weights (after shift)
    turnover: pd.Series
    costs: pd.Series
    trades: pd.Series = field(default=None)  # per-position trade returns, for expectancy
    params: dict = field(default_factory=dict)

    @property
    def equity(self) -> pd.Series:
        return (1 + self.returns.fillna(0)).cumprod()


def run(panel: Panel, weights: pd.DataFrame, cost: CostModel | None = None, name: str = "strategy",
        params: dict | None = None, max_gross: float = 1.0, fill: str = "close",
        session: str = "close_to_close") -> Result:
    """session:
    close_to_close  weights from data through close t, held from t+1 (default)
    open_to_close   weights at row t may use data through the OPEN of t only; bought at the open,
                    sold at the close of t (intraday round trip, no overnight risk)
    close_to_open   weights from data through close t, held overnight to the open of t+1
    """
    if session != "close_to_close":
        return _run_intraday(panel, weights, cost or CostModel(), name, params, max_gross, session)
    cost = cost or CostModel()
    w = weights.reindex(panel.close.index).reindex(columns=panel.close.columns).fillna(0.0)
    gross_exp = w.abs().sum(axis=1)
    scale = (max_gross / gross_exp).clip(upper=1.0).fillna(1.0)
    w = w.mul(scale, axis=0)  # no leverage beyond max_gross
    # liquidity: cap position notional at max_participation * ADV * 5 days to exit
    dv = panel.dollar_volume
    cap = (cost.max_participation * 5 * dv / cost.capital).reindex_like(w)
    w = w.clip(lower=-cap.fillna(0), upper=cap.fillna(0))  # unknown liquidity -> no position
    held = w.shift(1).fillna(0.0)  # decided at t, earning from t+1
    if fill == "next_open":
        # entry at next open: earn open(t+1)->close(t+1) on changed weights, close->close otherwise
        r_cc = panel.returns.fillna(0)
        r_oc = (panel.close / panel.open - 1).fillna(0)
        prev = held.shift(1).fillna(0.0)
        gross_r = (prev * r_cc + (held - prev) * r_oc).sum(axis=1)
    else:
        gross_r = (held * panel.returns.fillna(0)).sum(axis=1)
    turn_df = (w - w.shift(1).fillna(0)).abs()
    c = cost.cost_rate(turn_df, dv).sum(axis=1).shift(1).fillna(0)  # pay when trade executes
    borrow = (held.clip(upper=0).abs().sum(axis=1) * cost.short_borrow_bps_yr / 1e4 / 252)
    net = gross_r - c - borrow
    first = w.abs().sum(axis=1).gt(0).idxmax() if w.abs().sum().sum() > 0 else w.index[0]
    net, gross_r = net.loc[first:], gross_r.loc[first:]
    trades = _trade_returns(held.loc[first:], panel.returns.loc[first:].fillna(0))
    return Result(name, net, gross_r, held.loc[first:], turn_df.sum(axis=1).loc[first:],
                  c.loc[first:], trades, params or {})


def _run_intraday(panel, weights, cost, name, params, max_gross, session) -> Result:
    w = weights.reindex(panel.close.index).reindex(columns=panel.close.columns).fillna(0.0)
    scale = (max_gross / w.abs().sum(axis=1)).clip(upper=1.0).fillna(1.0)
    w = w.mul(scale, axis=0)
    dv = panel.dollar_volume.shift(1)  # liquidity known before the session
    cap = (cost.max_participation * dv / cost.capital).reindex_like(w)  # must exit same session
    w = w.clip(lower=-cap.fillna(0), upper=cap.fillna(0))
    if session == "open_to_close":
        held = w
        r = (panel.close / panel.open - 1)
    elif session == "close_to_open":
        held = w.shift(1).fillna(0.0)
        r = (panel.open / panel.close.shift(1) - 1)
    else:
        raise ValueError(session)
    r = r.where(np.isfinite(r), 0).fillna(0)
    gross = (held * r).sum(axis=1)
    # every position is a round trip inside the window: pay entry + exit
    c = 2 * cost.cost_rate(held.abs(), dv).sum(axis=1)
    borrow = held.clip(upper=0).abs().sum(axis=1) * cost.short_borrow_bps_yr / 1e4 / 252
    net = gross - c - borrow
    active = held.abs().sum(axis=1)
    first = active.gt(0).idxmax() if active.sum() > 0 else held.index[0]
    trades = (held * r).stack()
    trades = trades[held.stack() != 0].reset_index(drop=True)
    return Result(name, net.loc[first:], gross.loc[first:], held.loc[first:], (2 * active).loc[first:],
                  c.loc[first:], trades, params or {})


def _trade_returns(held: pd.DataFrame, rets: pd.DataFrame) -> pd.Series:
    """Approximate per-trade returns: contiguous same-sign holding spells per asset."""
    out = []
    sign = np.sign(held)
    contrib = held * rets
    for col in held.columns:
        s = sign[col].values
        c = contrib[col].values
        start = None
        acc = 0.0
        for i in range(len(s)):
            if s[i] != 0 and (start is None or s[i] != s[i - 1]):
                if start is not None:
                    out.append(acc)
                start, acc = i, 0.0
            if s[i] != 0:
                acc += c[i]
            elif start is not None:
                out.append(acc)
                start, acc = None, 0.0
        if start is not None:
            out.append(acc)
    return pd.Series(out, dtype=float)


def combine(results: dict[str, Result], alloc: pd.DataFrame) -> pd.Series:
    """Portfolio of strategy return streams with time-varying allocation (decided t, applied t+1)."""
    R = pd.DataFrame({k: v.returns for k, v in results.items()}).fillna(0)
    a = alloc.reindex(R.index).ffill().fillna(0).shift(1).fillna(0)
    return (R * a[R.columns]).sum(axis=1)

# ---- stats v1


import itertools
import math

import numpy as np
import pandas as pd
from scipy import stats as st

ANN = 252
EULER = 0.5772156649015329


# ------------------------------------------------------------ basic metrics
def metrics(r: pd.Series, trades: pd.Series | None = None, periods: int = ANN) -> dict:
    r = r.dropna()
    n = len(r)
    if n < 2 or r.std() == 0:
        return {"n_obs": n, "cagr": 0.0, "monthly": 0.0, "sharpe": 0.0, "sortino": 0.0,
                "calmar": 0.0, "max_dd": 0.0, "vol": 0.0, "profit_factor": float("nan"),
                "expectancy": float("nan"), "n_trades": 0, "win_rate": float("nan"),
                "skew": 0.0, "kurt": 3.0}
    eq = (1 + r).cumprod()
    years = n / periods
    cagr = eq.iloc[-1] ** (1 / years) - 1 if eq.iloc[-1] > 0 else -1.0
    dd = (eq / eq.cummax() - 1).min()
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
    if n < 10 or r.std() == 0:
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
def stationary_bootstrap_idx(n: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    p = 1.0 / mean_block
    idx = np.empty(n, dtype=int)
    idx[0] = rng.integers(n)
    jumps = rng.random(n) < p
    starts = rng.integers(0, n, n)
    for t in range(1, n):
        idx[t] = starts[t] if jumps[t] else (idx[t - 1] + 1) % n
    return idx


def bootstrap(r: pd.Series, n_boot: int = 1000, block: float = 20, seed: int = 0,
              horizon: int | None = None, periods: int = ANN) -> dict:
    """Block-bootstrap distributions of CAGR, Sharpe, max drawdown and loss probabilities."""
    x = r.dropna().values
    n = len(x)
    h = horizon or n
    rng = np.random.default_rng(seed)
    cagr, sharpe, mdd, ruin50, loss = [], [], [], [], []
    for _ in range(n_boot):
        idx = stationary_bootstrap_idx(max(h, n), block, rng)[:h]
        s = x[idx]
        eq = np.cumprod(1 + s)
        cagr.append(eq[-1] ** (periods / h) - 1 if eq[-1] > 0 else -1)
        sharpe.append(s.mean() / s.std() * math.sqrt(periods) if s.std() > 0 else 0)
        dd = (eq / np.maximum.accumulate(eq) - 1).min()
        mdd.append(dd)
        ruin50.append(dd <= -0.5)
        loss.append(eq[-1] < 1)
    q = lambda a, p: float(np.quantile(a, p))  # noqa: E731
    return {
        "cagr_p05": q(cagr, 0.05), "cagr_p50": q(cagr, 0.5), "cagr_p95": q(cagr, 0.95),
        "sharpe_p05": q(sharpe, 0.05), "sharpe_p50": q(sharpe, 0.5),
        "maxdd_p50": q(mdd, 0.5), "maxdd_p95": q(mdd, 0.05),
        "p_drawdown_50": float(np.mean(ruin50)), "p_loss": float(np.mean(loss)),
    }


def risk_of_ruin(r: pd.Series, years: float = 1.0, ruin: float = 0.5, n_boot: int = 2000,
                 leverage: float = 1.0, seed: int = 1) -> float:
    """P(drawdown deeper than `ruin` within `years`), block bootstrap, optional leverage scaling."""
    b = bootstrap(r * leverage, n_boot=n_boot, horizon=int(years * ANN), seed=seed)
    return b["p_drawdown_50"] if ruin == 0.5 else float("nan")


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
        best = np.nanargmax(is_sr)
        rank = st.rankdata(np.nan_to_num(oos_sr, nan=-1e9))[best] / (N + 1)
        logits.append(math.log(rank / (1 - rank)))
    logits = np.array(logits)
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
    eq = (1 + r.fillna(0)).cumprod()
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
