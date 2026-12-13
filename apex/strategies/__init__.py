"""Strategy library. Every strategy: f(panel, **params) -> target weights (index=dates, cols=symbols).

Weights at date t may use data up to and including the close of t only. The
backtester applies them from t+1. Long/short weights are allowed when the
hypothesis calls for it; the hypothesis registry records which.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

from ..data import Panel
from ..regime import rule_regime

REGISTRY: dict = {}


def strategy(name):
    def deco(f):
        REGISTRY[name] = f
        return f
    return deco


def _ann(panel: Panel) -> int:
    return 365 if (panel.close.index.dayofweek >= 5).mean() > 0.1 else 252


def _vol(panel: Panel, n=60):
    return panel.returns.rolling(n, min_periods=n // 2).std() * np.sqrt(_ann(panel))


def _live(panel: Panel) -> pd.Series:
    """Number of assets with a price on each date (equal-weight divisor; pre-inception assets excluded)."""
    return panel.close.notna().sum(axis=1).replace(0, np.nan)


def _topk(score: pd.DataFrame, k: int, long_short: bool = False) -> pd.DataFrame:
    rank = score.rank(axis=1, ascending=False, method="first")
    n = score.notna().sum(axis=1)
    w = (rank <= k).astype(float).div(k)
    if long_short:
        w = w - (rank > (n - k).values[:, None]).astype(float).div(k)
    return w.where(score.notna(), 0.0)


def _rebalance(w: pd.DataFrame, every: int) -> pd.DataFrame:
    if every <= 1:
        return w
    mask = np.arange(len(w)) % every == 0
    return w.where(pd.Series(mask, index=w.index), np.nan).ffill().fillna(0)


# ---------------------------------------------------------------- directional
@strategy("tsmom")
def tsmom(panel, lookback=252, vol_target=0.15, long_only=True, rebalance=21):
    sig = np.sign(panel.close.pct_change(lookback, fill_method=None))
    if long_only:
        sig = sig.clip(lower=0)
    w = (sig * (vol_target / _vol(panel)).clip(upper=2)).div(_live(panel), axis=0)
    return _rebalance(w.fillna(0), rebalance)


@strategy("xs_momentum")
def xs_momentum(panel, lookback=126, skip=21, top=3, rebalance=21, long_short=False):
    score = panel.close.shift(skip) / panel.close.shift(lookback) - 1
    return _rebalance(_topk(score, top, long_short), rebalance)


@strategy("trend_ma")
def trend_ma(panel, fast=50, slow=200, rebalance=5):
    f = panel.close.rolling(fast, min_periods=int(fast * 0.9)).mean()
    s = panel.close.rolling(slow, min_periods=int(slow * 0.9)).mean()
    w = ((f > s) & panel.close.notna()).astype(float).where(s.notna(), 0)
    return _rebalance(w.div(_live(panel), axis=0).fillna(0), rebalance)


@strategy("mom_accel")
def mom_accel(panel, short=63, long=126, top=3, rebalance=21):
    m_s = panel.close.pct_change(short, fill_method=None)
    m_l = panel.close.pct_change(long, fill_method=None)
    score = (m_s - m_l * short / long).where(m_s > 0)  # accelerating and positive
    return _rebalance(_topk(score, top), rebalance)


@strategy("dual_momentum")
def dual_momentum(panel, lookback=252, top=2, rebalance=21):
    m = panel.close.pct_change(lookback, fill_method=None)
    return _rebalance(_topk(m.where(m > 0), top), rebalance)


@strategy("breakout")
def breakout(panel, window=55, exit_window=20):
    hi = panel.close.rolling(window).max().shift(1)
    lo = panel.close.rolling(exit_window).min().shift(1)
    state = pd.DataFrame(np.nan, index=panel.close.index, columns=panel.close.columns)
    state[panel.close > hi] = 1.0
    state[panel.close < lo] = 0.0
    w = state.ffill().fillna(0).where(panel.close.notna(), 0)
    return w.div(_live(panel), axis=0).fillna(0)


# ----------------------------------------------------------------- reversion
@strategy("mean_reversion")
def mean_reversion(panel, lookback=5, z_entry=-1.5, trend_filter=200, hold=5):
    r = panel.close.pct_change(lookback, fill_method=None)
    z = (r - r.rolling(252).mean()) / r.rolling(252).std()
    ok = panel.close > panel.close.rolling(trend_filter).mean() if trend_filter else True
    entry = (z < z_entry) & ok
    w = entry.astype(float).replace(0, np.nan).ffill(limit=hold - 1).fillna(0)
    return w.div(w.shape[1] / 3).clip(upper=1 / 3)


@strategy("rsi2")
def rsi2(panel, n=2, entry=10, exit_=70, trend_filter=200):
    d = panel.close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n).mean()
    rsi = 100 - 100 / (1 + up / dn.replace(0, np.nan))
    ok = panel.close > panel.close.rolling(trend_filter).mean()
    state = pd.DataFrame(np.nan, index=rsi.index, columns=rsi.columns)
    state[(rsi < entry) & ok] = 1.0
    state[rsi > exit_] = 0.0
    w = state.ffill().fillna(0)
    return w.div(w.shape[1] / 3).clip(upper=1 / 3)


@strategy("pairs")
def pairs(panel, window=120, z_entry=2.0, z_exit=0.5, max_pairs=3, min_corr=0.8):
    """Rolling-hedge-ratio spread reversion on the most correlated pairs (chosen on trailing data)."""
    lp = np.log(panel.close)
    rets = panel.returns
    cols = list(panel.close.columns)
    w = pd.DataFrame(0.0, index=panel.close.index, columns=cols)
    # pick pairs once per year using only the trailing year
    years = sorted(set(panel.close.index.year))
    for y in years[1:]:
        hist = rets[rets.index.year == y - 1]
        if len(hist) < 200:
            continue
        c = hist.corr().where(np.triu(np.ones((len(cols), len(cols)), bool), 1)).stack()
        chosen = c[c > min_corr].sort_values(ascending=False).head(max_pairs).index
        span = panel.close.index[panel.close.index.year == y]
        for a, b in chosen:
            beta = (lp[a].rolling(window).cov(lp[b]) / lp[b].rolling(window).var())
            spread = lp[a] - beta * lp[b]
            z = (spread - spread.rolling(window).mean()) / spread.rolling(window).std()
            pos = pd.Series(np.nan, index=z.index)
            pos[z > z_entry], pos[z < -z_entry] = -1.0, 1.0
            pos[z.abs() < z_exit] = 0.0
            pos = pos.ffill().fillna(0).loc[span]
            scale = 1 / (2 * max_pairs)
            w.loc[span, a] += pos * scale
            w.loc[span, b] -= pos * beta.loc[span].clip(0, 3).fillna(1) * scale
    return w


# ---------------------------------------------------------------- volatility
@strategy("vol_squeeze")
def vol_squeeze(panel, window=20, pct=0.2, lookback=252, hold=10):
    m, s = panel.close.rolling(window).mean(), panel.close.rolling(window).std()
    width = (2 * s / m)
    rank = width.rolling(lookback, min_periods=126).rank(pct=True)
    squeezed = rank.shift(1) < pct
    entry = squeezed & (panel.close > m + 2 * s)
    w = entry.astype(float).replace(0, np.nan).ffill(limit=hold - 1).fillna(0)
    return w.div(w.shape[1] / 3).clip(upper=1 / 3)


@strategy("low_vol")
def low_vol(panel, window=126, top=3, rebalance=21):
    return _rebalance(_topk(-_vol(panel, window), top), rebalance)


@strategy("vol_target_market")
def vol_target_market(panel, target=0.15, window=20, asset=None):
    a = asset or panel.close.columns[0]
    v = panel.returns[a].rolling(window).std() * np.sqrt(_ann(panel))
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    w[a] = (target / v).clip(upper=1.0)
    return w.fillna(0)


# ------------------------------------------------------------ cross-asset
@strategy("lead_lag")
def lead_lag(panel, leader=None, lag=1, threshold=0.0):
    """If the leader rose over the last `lag` days, hold the followers (tests slow diffusion)."""
    lead = leader or panel.close.columns[0]
    lr = panel.close[lead].pct_change(lag)
    sig = (lr > threshold).astype(float)
    followers = [c for c in panel.close.columns if c != lead]
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    w[followers] = np.outer(sig.values, np.ones(len(followers))) / max(len(followers), 1)
    return w


# ------------------------------------------------------------------- regime
@strategy("regime_adaptive")
def regime_adaptive(panel, market=None, top=3, lookback=126):
    """Momentum in calm uptrends, low-vol defensives in volatile uptrends, cash in downtrends."""
    mkt = market or panel.close.columns[0]
    lab = rule_regime(panel.close[mkt])
    mom = _topk(panel.close.pct_change(lookback, fill_method=None), top)
    lv = _topk(-_vol(panel, 63), top)
    up_lo = pd.DataFrame(np.repeat((lab == "up_lovol").values[:, None], mom.shape[1], 1), mom.index, mom.columns)
    up_hi = pd.DataFrame(np.repeat((lab == "up_hivol").values[:, None], lv.shape[1], 1), lv.index, lv.columns)
    w = mom.where(up_lo, 0) + lv.where(up_hi, 0)
    return _rebalance(w, 5)


# ---------------------------------------------------------- machine learning
def _features(panel: Panel) -> dict[str, pd.DataFrame]:
    c, r = panel.close, panel.returns
    f = {
        "r1": r, "r5": c.pct_change(5, fill_method=None), "r21": c.pct_change(21, fill_method=None),
        "r63": c.pct_change(63, fill_method=None), "r252": c.pct_change(252, fill_method=None),
        "vol21": r.rolling(21).std(), "vol63": r.rolling(63).std(),
        "dist_ma50": c / c.rolling(50).mean() - 1, "dist_ma200": c / c.rolling(200).mean() - 1,
        "hi_dist": c / c.rolling(252).max() - 1,
        "dv_z": (panel.dollar_volume / panel.dollar_volume.rolling(126).mean()) - 1,
    }
    # cross-sectional ranks remove market level effects
    return {k: v.rank(axis=1, pct=True) for k, v in f.items()}


@strategy("ml_classifier")
def ml_classifier(panel, model="logit", horizon=5, top=3, refit=63, min_train=756, embargo=None):
    """Walk-forward classifier predicting P(next-`horizon`-day return beats cross-sectional median).
    Training labels end `horizon` + embargo days before the prediction date (purging)."""
    embargo = horizon if embargo is None else embargo
    feats = _features(panel)
    names = list(feats)
    fwd = panel.close.shift(-horizon) / panel.close - 1
    y = fwd.gt(fwd.median(axis=1), axis=0).astype(float).where(fwd.notna())
    stacked = pd.concat({k: v.stack(future_stack=True) for k, v in feats.items()}, axis=1)
    stacked["y"] = y.stack(future_stack=True)
    dates = panel.close.index
    F = np.stack([feats[k].reindex(index=dates, columns=panel.close.columns).values for k in names], axis=2)
    proba = pd.DataFrame(np.nan, index=dates, columns=panel.close.columns)
    clf = None
    for i in range(min_train, len(dates)):
        if clf is None or (i - min_train) % refit == 0:
            cutoff = dates[i - horizon - embargo]  # purge: labels must be fully known before i
            tr = stacked.loc[:cutoff].dropna()
            if len(tr) < 1000 or tr.y.nunique() < 2:
                continue
            clf = (LogisticRegression(C=0.1, max_iter=500) if model == "logit"
                   else HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05))
            clf.fit(tr[names].values, tr.y.values)
        if clf is None:
            continue
        x = F[i]
        ok = ~np.isnan(x).any(axis=1)
        if ok.any():
            proba.iloc[i, np.where(ok)[0]] = clf.predict_proba(x[ok])[:, 1]
    return _rebalance(_topk(proba.where(proba > 0.5), top), horizon)


@strategy("ensemble")
def ensemble(panel, members=("tsmom", "xs_momentum", "trend_ma", "low_vol")):
    ws = [REGISTRY[m](panel) for m in members]
    w = sum(x.reindex_like(ws[0]).fillna(0) for x in ws) / len(ws)
    return w


@strategy("buy_hold")
def buy_hold(panel, asset=None):
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    if asset:
        w[asset] = 1.0
    else:
        w[:] = 1.0 / w.shape[1]
    return w.where(panel.close.notna(), 0.0)


# --------------------------------------------- session strategies (open->close, close->open)
# Run with hypothesis field `session`. For open_to_close, weights at row t may use the OPEN of t
# but nothing later from day t (enforced by test_intraday_causality).
@strategy("gap_fade")
def gap_fade(panel, min_gap=0.01, max_gap=0.06, trend_filter=200, direction="reversal", top=3):
    """Gap reversal (fade) or continuation, entered at the open, exited at the close."""
    prev = panel.close.shift(1)
    gap = panel.open / prev - 1
    ok = (prev > prev.rolling(trend_filter).mean()) if trend_filter else pd.DataFrame(True, prev.index, prev.columns)
    if direction == "reversal":      # buy down-gaps in uptrends
        sel = (gap < -min_gap) & (gap > -max_gap) & ok
        score = -gap
    else:                            # buy up-gaps (continuation)
        sel = (gap > min_gap) & (gap < max_gap) & ok
        score = gap
    return _topk(score.where(sel), top)


@strategy("overnight")
def overnight(panel, trend_filter=0, top=0):
    """Hold close->open only (tests the overnight-return anomaly)."""
    c = panel.close
    w = pd.DataFrame(1.0, index=c.index, columns=c.columns).where(c.notna(), 0)
    if trend_filter:
        w = w.where(c > c.rolling(trend_filter).mean(), 0)
    if top:
        return _topk(c.pct_change(126, fill_method=None).where(w > 0), top)
    return w.div(w.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)


# ------------------------------------------------------------ funding rates (crypto perps)
def _funding_z(panel, window):
    f = panel.meta.get("funding", {})
    cols = {c: f[c].reindex(panel.close.index).ffill(limit=2) for c in panel.close.columns if c in f}
    if not cols:
        return pd.DataFrame(np.nan, index=panel.close.index, columns=panel.close.columns)
    fd = pd.DataFrame(cols).reindex(columns=panel.close.columns)
    m, sd = fd.rolling(window, min_periods=window // 2).mean(), fd.rolling(window, min_periods=window // 2).std()
    return (fd - m) / sd


@strategy("funding_filter")
def funding_filter(panel, z_window=90, z_exit=1.5, trend=0):
    """Hold coins unless perpetual funding is extremely high (crowded, overheated longs)."""
    z = _funding_z(panel, z_window)
    w = (z < z_exit).astype(float).where(z.notna(), 0)
    if trend:
        w = w.where(panel.close > panel.close.rolling(trend).mean(), 0)
    n = z.notna().sum(axis=1).replace(0, np.nan)
    return w.div(n, axis=0).fillna(0)


@strategy("funding_contrarian")
def funding_contrarian(panel, z_window=90, z_entry=-1.5, hold=10):
    """Buy after extremely negative funding (crowded shorts), hold `hold` days."""
    z = _funding_z(panel, z_window)
    entry = (z < z_entry)
    w = entry.astype(float).replace(0, np.nan).ffill(limit=hold - 1).fillna(0)
    n = z.notna().sum(axis=1).replace(0, np.nan)
    return w.div(n, axis=0).fillna(0)


# ------------------------------------------------- v0.3.0: calendar, allocation, vol management
def _pick(panel, assets):
    """Columns named in a comma-separated `assets` string that exist in the panel (all if none match)."""
    want = [a.strip() for a in (assets or "").split(",") if a.strip()]
    have = [a for a in want if a in panel.close.columns]
    return have or list(panel.close.columns)


def _next_bday(idx: pd.DatetimeIndex) -> pd.DatetimeIndex:
    # weights at t earn the return of the next NYSE session; the exchange calendar is known in advance
    from ..calendar import next_session
    return next_session(idx)


@strategy("turn_of_month")
def turn_of_month(panel, before=1, after=3, assets="SPY,QQQ,IWM"):
    """Hold equities over the last `before` and first `after` NYSE sessions of each month
    (Lakonishok-Smidt 1988, McConnell-Xu 2008). Uses only the exchange calendar, never prices."""
    from ..calendar import session_position_in_month
    cols = _pick(panel, assets)
    idx = panel.close.index
    from_start, from_end = session_position_in_month(_next_bday(idx))
    on = (from_end <= before) | (from_start <= after)
    w = pd.DataFrame(0.0, index=idx, columns=panel.close.columns)
    w.loc[on, cols] = 1.0 / len(cols)
    return w.where(panel.close.notna(), 0.0)


@strategy("halloween")
def halloween(panel, assets="SPY", months="11,12,1,2,3,4"):
    """'Sell in May': hold equities only November-April (Bouman-Jacobsen 2002)."""
    cols = _pick(panel, assets)
    keep = {int(m) for m in str(months).split(",")}
    on = _next_bday(panel.close.index).month.isin(keep)
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    w.loc[on, cols] = 1.0 / len(cols)
    return w.where(panel.close.notna(), 0.0)


@strategy("vol_managed")
def vol_managed(panel, asset=None, target=0.15, window=21, rebalance=5, max_lev=1.0):
    """Exposure inversely proportional to recent realized volatility (Moreira-Muir 2017),
    no leverage by default, rebalanced every `rebalance` bars to keep costs down."""
    if asset is not None and asset not in panel.close.columns:
        raise KeyError(f"vol_managed: asset {asset} not in universe")
    a = asset or panel.close.columns[0]
    v = panel.returns[a].rolling(window, min_periods=window).std() * np.sqrt(_ann(panel))
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    w[a] = (target / v).clip(upper=max_lev)
    return _rebalance(w.fillna(0), rebalance)


@strategy("vaa")
def vaa(panel, risky="SPY,EFA,EEM,TLT", defensive="LQD,IEF,SHY", top=1, rebalance=21):
    """Vigilant Asset Allocation (Keller-Keuning 2017): 13612W momentum; if any risky asset has
    non-positive momentum, move everything to the best defensive asset ('breadth' crash protection)."""
    c = panel.close
    m = (12 * c.pct_change(21, fill_method=None) + 4 * c.pct_change(63, fill_method=None)
         + 2 * c.pct_change(126, fill_method=None) + c.pct_change(252, fill_method=None))
    r = [x for x in _pick(panel, risky) if x in c.columns]
    d = [x for x in _pick(panel, defensive) if x in c.columns and x not in r] or r
    ready = m[r].notna().all(axis=1)
    risk_on = (m[r] > 0).all(axis=1) & ready
    w = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    w_r = _topk(m[r], top)
    w_d = _topk(m[d], 1)
    w.loc[:, r] = w_r.where(risk_on, 0.0)
    w.loc[:, d] = w.loc[:, d].values + w_d.where(~risk_on & ready, 0.0).values
    return _rebalance(w.fillna(0), rebalance)


@strategy("inverse_vol")
def inverse_vol(panel, assets="SPY,TLT,GLD", window=63, rebalance=21):
    """Naive risk parity: weights proportional to 1/volatility across stocks, bonds and gold."""
    cols = _pick(panel, assets)
    iv = 1.0 / _vol(panel, window)[cols]
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    w[cols] = iv.div(iv.sum(axis=1), axis=0)
    return _rebalance(w.fillna(0), rebalance)


# ------------------------------------------- independently proposed (ChatGPT audit) GPT001-GPT006
@strategy("crypto_rm_momentum")
def crypto_rm_momentum(panel, lookback=28, vol_lookback=28, top=2, port_vol_target=0.30, max_weight=0.5,
                       rebalance=7):
    """GPT001: risk-adjusted cross-sectional crypto momentum with absolute-momentum filter, a
    portfolio volatility target (conservative estimator: assumes correlation 1, so portfolio vol =
    sum of w_i * vol_i), a per-asset cap, long-only, no leverage; the rest is cash."""
    c = panel.close
    lr = np.log(c / c.shift(lookback))
    vol = np.log(c / c.shift(1)).rolling(vol_lookback, min_periods=vol_lookback).std() * np.sqrt(_ann(panel))
    score = (lr / vol).where((lr > 0) & c.notna())
    w = _topk(score, top).clip(upper=max_weight)
    port_vol = (w * vol).sum(axis=1)
    scale = (port_vol_target / port_vol.replace(0, np.nan)).clip(upper=1.0).fillna(0)
    return _rebalance(w.mul(scale, axis=0).fillna(0), rebalance)


def _pairs(spec):
    out = []
    for p in str(spec).split(","):
        lead, follow = p.split(">")
        out.append((lead.strip(), follow.strip()))
    return out


@strategy("residual_divergence")
def residual_divergence(panel, pairs="USO>JETS,TLT>QQQ,UUP>GLD,CPER>XLI,SMH>QQQ", window=126, z=2.0, hold=5,
                        direction="convergence"):
    """GPT002: for each (leader>follower) pair, regress follower returns on leader returns over the
    previous `window` bars (coefficients known before t); the standardized residual of day t is a
    divergence. convergence: buy the follower after a large NEGATIVE residual (lagged the leader);
    continuation: buy it after a large POSITIVE residual. Hold `hold` bars, long-only, 1/n_pairs each."""
    r = panel.returns
    w = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
    prs = [(a, b) for a, b in _pairs(pairs) if a in r.columns and b in r.columns]
    for a, b in prs:
        x, y = r[a], r[b]
        mx, my = x.rolling(window, min_periods=window).mean(), y.rolling(window, min_periods=window).mean()
        beta = (x.rolling(window, min_periods=window).cov(y) / x.rolling(window, min_periods=window).var()).shift(1)
        alpha = (my - beta.shift(0) * mx).shift(1)
        e = y - alpha - beta * x
        sd = e.rolling(window, min_periods=window // 2).std().shift(1)
        zz = e / sd
        sig = (zz < -z) if direction == "convergence" else (zz > z)
        sig = sig & panel.close[b].notna()
        on = sig.astype(float).replace(0, np.nan).ffill(limit=hold - 1).fillna(0)
        w[b] = w[b] + on / max(len(prs), 1)
    return w


@strategy("residual_momentum")
def residual_momentum(panel, market="SPY", beta_window=126, mom_window=63, top=3, rebalance=21):
    """GPT003: rank sector ETFs by the sum of market-residual returns over `mom_window`, with intercept
    and beta estimated from the PRIOR `beta_window` bars; long-only top-k with positive residual
    momentum. A beta-adjusted ranking does not make the long-only portfolio beta-neutral."""
    r = panel.returns
    if market not in r.columns:
        raise KeyError(f"residual_momentum: market {market} not in universe")
    m = r[market]
    assets = [c_ for c_ in r.columns if c_ != market]
    res = pd.DataFrame(np.nan, index=r.index, columns=r.columns)
    vm = m.rolling(beta_window, min_periods=beta_window).var().shift(1)
    mm = m.rolling(beta_window, min_periods=beta_window).mean().shift(1)
    for a in assets:
        b = (r[a].rolling(beta_window, min_periods=beta_window).cov(m).shift(1) / vm)
        al = r[a].rolling(beta_window, min_periods=beta_window).mean().shift(1) - b * mm
        res[a] = r[a] - al - b * m
    score = res.rolling(mom_window, min_periods=mom_window).sum()
    score = score.where((score > 0) & panel.close.notna())
    score[market] = np.nan
    return _rebalance(_topk(score, top), rebalance)


@strategy("breadth_overlay")
def breadth_overlay(panel, market="SPY", trend=100, lookback=20, delta=0.25, mode="deterioration", rebalance=5):
    """GPT004 market-exposure overlay on `market` using sector-ETF participation (NOT full stock breadth).
    breadth = share of sector ETFs above their `trend`-bar average.
    deterioration (GPT004a): hold the market, except go to cash while the market is above its trend
      average but breadth has fallen by >= `delta` over `lookback` bars.
    improvement (GPT004b): simple trend timing (hold the market only above its trend average), except
      also hold it while below trend if breadth has risen by >= `delta` over `lookback` bars."""
    c = panel.close
    if market not in c.columns:
        raise KeyError(f"breadth_overlay: market {market} not in universe")
    sect = [x for x in c.columns if x != market]
    ma = c[sect].rolling(trend, min_periods=trend).mean()
    above = (c[sect] > ma).where(ma.notna() & c[sect].notna())
    breadth = above.mean(axis=1)
    db = breadth - breadth.shift(lookback)
    mkt_up = c[market] > c[market].rolling(trend, min_periods=trend).mean()
    ready = breadth.notna() & db.notna() & c[market].rolling(trend, min_periods=trend).mean().notna()
    if mode == "deterioration":
        on = ~(mkt_up & (db <= -delta))
    elif mode == "improvement":
        on = mkt_up | (db >= delta)
    else:
        raise ValueError(mode)
    w = pd.DataFrame(0.0, index=c.index, columns=c.columns)
    w[market] = (on & ready).astype(float)
    return _rebalance(w, rebalance)


@strategy("downside_momentum")
def downside_momentum(panel, lookback=63, dd_lookback=63, top=3, rebalance=21, floor=0.05, target=0.0):
    """GPT005: rank by trailing cumulative return / annualized downside semideviation (relative to
    `target`, floored at `floor` to avoid near-zero denominators); positive absolute momentum filter."""
    r = panel.returns
    cum = panel.close / panel.close.shift(lookback) - 1
    down = np.minimum(r - target, 0)
    semi = np.sqrt((down ** 2).rolling(dd_lookback, min_periods=dd_lookback).mean()) * np.sqrt(_ann(panel))
    score = (cum / semi.clip(lower=floor)).where((cum > 0) & panel.close.notna())
    return _rebalance(_topk(score, top), rebalance)


@strategy("hysteresis_momentum")
def hysteresis_momentum(panel, lookback=63, top=3, retain=5, rebalance=5):
    """GPT006: momentum with a retention band. On each review date, holdings stay while they rank
    within `retain` and keep positive momentum; empty slots go to the best-ranked eligible
    non-holdings. retain == top is the identical strategy without hysteresis (the control)."""
    mom = panel.close / panel.close.shift(lookback) - 1
    mom = mom.where(panel.close.notna())
    rank = mom.where(mom > 0).rank(axis=1, ascending=False, method="first")
    cols = list(panel.close.columns)
    W = np.zeros((len(mom), len(cols)))
    held: list[int] = []
    for i in range(len(mom)):
        if i % rebalance == 0:
            rk = rank.iloc[i].values
            held = [j for j in held if np.isfinite(rk[j]) and rk[j] <= retain]
            for j in np.argsort(np.where(np.isfinite(rk), rk, np.inf)):
                if len(held) >= top or not np.isfinite(rk[j]):
                    break
                if j not in held:
                    held.append(j)
        for j in held:
            W[i, j] = 1.0 / top
    return pd.DataFrame(W, index=mom.index, columns=cols)
