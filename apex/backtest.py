"""Portfolio backtester (engine v2) with exact self-financing accounting.

Timing convention (engine v2, see docs/EXECUTION_MODEL_STANDARD.md):
  signal time   a strategy returns target weights computed from data through the CLOSE of row t.
  order time    after that close.
  fill time     fill="next_open" (default): the OPEN of row t+1, the first price an order sent
                after the close can actually trade at.  fill="next_close": the close of t+1.
                fill="close": the close of t itself (market-on-close); only valid when every
                signal input is known before the closing-auction cutoff, so it is kept for
                reproducing engine v1 and for explicitly pre-close signals.
  attribution   positions held before the fill earn close(t)->fill; the new positions earn
                fill->close(t+1). Weights drift with prices between trades; trades happen only
                when the target changes, a previous order was only partly filled, or (optional)
                drift exceeds `drift_band`. Costs are charged on actual traded notional.
Missing prices: an asset with no price at the fill cannot be traded that day (its position is
carried and marked at the last price); an asset that has never had a price cannot be bought.
Liquidity: each day's traded notional per asset is capped at max_participation x 20-day
dollar volume known before the day; unknown liquidity allows exits only.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import Panel

ENGINE_VERSION = "2.1.0"
# per-side crypto cost scenarios (bps of traded notional): quoted half-spread + broker markup + slippage
CRYPTO_COST_SCENARIOS = {"optimistic": 25.0, "intermediate": 50.0, "observed_stress": 95.0, "severe_stress": 150.0}
EQUITY_COST_MULTIPLIERS = {"1x": 1.0, "2x": 2.0, "3x": 3.0}


def periods_per_year(index: pd.Index) -> int:
    """365 for calendars that trade on weekends (crypto), 252 otherwise."""
    idx = pd.DatetimeIndex(index)
    if len(idx) == 0:
        return 252
    return 365 if (idx.dayofweek >= 5).mean() > 0.1 else 252


@dataclass
class CostModel:
    """Per-side costs in basis points of traded notional.

    half_spread_bps: per-side crossing cost (half the quoted spread plus any broker markup).
    impact_coef: square-root market impact, bps per sqrt(participation %).
    commission_bps: explicit fees (0 at Robinhood for stocks; crypto markup is in half_spread).
    max_participation: cap on one day's trade size as a fraction of 20-day dollar volume.
    """
    half_spread_bps: float = 2.0
    impact_coef: float = 10.0
    commission_bps: float = 0.0
    max_participation: float = 0.01
    capital: float = 10_000.0
    short_borrow_bps_yr: float = 50.0
    scenario: str = "base"

    @classmethod
    def for_asset(cls, kind: str, capital: float = 10_000.0, scenario: str | None = None) -> "CostModel":
        presets = {
            "etf": cls(half_spread_bps=1.0, impact_coef=5.0, capital=capital),
            "stock": cls(half_spread_bps=3.0, impact_coef=10.0, capital=capital),
            "smallcap": cls(half_spread_bps=15.0, impact_coef=30.0, capital=capital),
            # Robinhood crypto: no commission, cost is the spread markup. Engine v2 base case is the
            # 'intermediate' 50 bps per side (v1 used 25); see docs/EXECUTION_MODEL_STANDARD.md
            "crypto": cls(half_spread_bps=50.0, impact_coef=10.0, capital=capital, scenario="intermediate"),
        }
        c = presets[kind]
        if scenario:
            if kind == "crypto" and scenario in CRYPTO_COST_SCENARIOS:
                c.half_spread_bps = CRYPTO_COST_SCENARIOS[scenario]
            elif scenario in EQUITY_COST_MULTIPLIERS:
                m = EQUITY_COST_MULTIPLIERS[scenario]
                c.half_spread_bps *= m
                c.impact_coef *= m
            else:
                raise ValueError(f"unknown cost scenario {scenario} for {kind}")
            c.scenario = scenario
        return c

    def bps(self, trade_frac: np.ndarray, equity_ccy: float, dv: np.ndarray) -> np.ndarray:
        """Per-asset cost in bps for trades given as fractions of equity."""
        b = np.full(trade_frac.shape, self.half_spread_bps + self.commission_bps, dtype=float)
        if self.impact_coef:
            part = np.where(np.isfinite(dv) & (dv > 0), np.abs(trade_frac) * equity_ccy / np.where(dv > 0, dv, 1), 0.0)
            b = b + self.impact_coef * np.sqrt(part * 100)
        return b

    def cost_rate(self, turnover: pd.DataFrame, dollar_volume: pd.DataFrame | None) -> pd.DataFrame:
        """Vectorized per-side cost (used by session strategies)."""
        bps = self.half_spread_bps + self.commission_bps
        if dollar_volume is not None and self.impact_coef:
            notional = turnover * self.capital
            part = (notional / dollar_volume.reindex_like(turnover)).fillna(0).clip(lower=0)
            bps = bps + self.impact_coef * np.sqrt(part * 100)
        return turnover * bps / 1e4


@dataclass
class Result:
    name: str
    returns: pd.Series            # per-bar net returns (after costs and borrow)
    gross: pd.Series              # per-bar returns before costs
    weights: pd.DataFrame         # weights held after each day's trade (drifted between trades)
    turnover: pd.Series           # actual traded notional / equity per bar
    costs: pd.Series              # costs / equity per bar
    trades: pd.Series = field(default=None)  # NET returns of CLOSED trades (on entry notional)
    params: dict = field(default_factory=dict)
    meta: dict = field(default_factory=dict)

    @property
    def equity(self) -> pd.Series:
        return (1 + self.returns.fillna(0)).cumprod()


def run(panel: Panel, weights: pd.DataFrame, cost: CostModel | None = None, name: str = "strategy",
        params: dict | None = None, max_gross: float = 1.0, fill: str = "next_open",
        session: str = "close_to_close", drift_band: float | None = None) -> Result:
    """session:
    close_to_close  weights from data through close t, filled per `fill` (default next open)
    open_to_close   weights at row t may use data through the OPEN of t; bought at that open and sold
                    at the close (EXPLORATORY: the signal price and the fill price are the same print)
    close_to_open   weights from data through close t, bought at that close, sold at the next open
                    (EXPLORATORY for the same reason)
    """
    if session != "close_to_close":
        return _run_intraday(panel, weights, cost or CostModel(), name, params, max_gross, session)
    return simulate(panel, weights, cost or CostModel(), name, params, max_gross, fill, drift_band)


def simulate(panel: Panel, weights: pd.DataFrame, cost: CostModel, name: str = "strategy",
             params: dict | None = None, max_gross: float = 1.0, fill: str = "next_open",
             drift_band: float | None = None) -> Result:
    if fill not in ("next_open", "next_close", "close"):
        raise ValueError(f"unsupported fill {fill}")
    idx, cols = panel.close.index, panel.close.columns
    W = weights.reindex(index=idx, columns=cols).astype(float).fillna(0.0).values
    gross_w = np.abs(W).sum(axis=1)
    W = W * np.minimum(1.0, max_gross / np.where(gross_w > 0, gross_w, 1.0))[:, None]
    C = panel.close.values.astype(float)
    O = panel.open.reindex(index=idx, columns=cols).values.astype(float)
    Cf = panel.close.ffill().values.astype(float)          # last known close (mark price)
    # 20-day average dollar volume, from at least one observed day, known before the fill
    dv_df = (panel.close * panel.volume.reindex_like(panel.close)).rolling(20, min_periods=1).mean()
    dv = dv_df.shift(1).values            # never includes the fill bar's own volume (red team F10)
    dv = np.where(np.isfinite(dv) & (dv <= 0), np.nan, dv)   # zero volume = unknown: exits allowed (F12b)
    P = periods_per_year(idx)
    T, N = C.shape
    fin = np.isfinite
    h = np.zeros(N)
    V = 1.0
    last_target, pending, pend_mask = None, False, None
    ret, gross, cst, turn = np.zeros(T), np.zeros(T), np.zeros(T), np.zeros(T)
    held = np.zeros((T, N))
    pnl = np.zeros((T, N))          # post-trade net P&L per asset (costs, borrow), units of initial capital
    pnl_pre = np.zeros((T, N))      # pre-trade segment P&L (belongs to the position held before the fill)
    h_before = np.zeros((T, N))
    n_partial = n_blocked = 0
    borrow_rate = cost.short_borrow_bps_yr / 1e4 / P
    for i in range(1, T):
        d = i - 1                    # decision row
        prev_c = Cf[d]
        full = np.where(fin(C[i]) & fin(prev_c), C[i] / np.where(fin(prev_c), prev_c, 1) - 1, 0.0)
        if fill == "next_open":
            tradable = fin(O[i]) & fin(prev_c)
            r_pre = np.where(tradable, O[i] / np.where(fin(prev_c), prev_c, 1) - 1, full)
            r_post = np.where(tradable & fin(C[i]), C[i] / np.where(fin(O[i]), O[i], 1) - 1, 0.0)
        elif fill == "close":        # trade at the decision close, then hold through close i
            tradable = fin(C[d]) & fin(C[i])
            r_pre, r_post = np.zeros(N), full
        else:                        # next_close: hold old weights all day, trade at close i
            tradable = fin(C[i]) & fin(prev_c)
            r_pre, r_post = full, np.zeros(N)
        r_pre = np.nan_to_num(r_pre)
        r_post = np.nan_to_num(r_post)
        V0 = V
        # 1) pre-trade segment on existing (drifted) weights
        g1 = float(h @ r_pre)
        a_pre = V0 * h * r_pre
        if 1 + g1 <= 0:              # capital wiped out
            ret[i], V = -1.0, 0.0
            break
        h = h * (1 + r_pre) / (1 + g1)
        Vp = V0 * (1 + g1)
        h_pre_trade = h.copy()
        # 2) trade
        tgt_req = W[d]
        changed = last_target is None or np.any(np.abs(tgt_req - last_target) > 1e-12)
        drift = drift_band is not None and np.any(np.abs(h - tgt_req) > drift_band)
        c_asset = np.zeros(N)
        if changed or pending or drift:
            target = np.where(tradable, tgt_req, h)
            if not (changed or drift) and pend_mask is not None:
                target = np.where(pend_mask, target, h)    # retry only what is still pending (F12c)
            n_blocked += int(np.sum(~tradable & (np.abs(tgt_req - h) > 1e-9)))
            delta = target - h
            cap = cost.max_participation * dv[i] / (cost.capital * Vp) if Vp > 0 else np.zeros(N)
            reducing = (np.sign(delta) == -np.sign(h)) & (np.abs(delta) <= np.abs(h) + 1e-12)
            allowed = np.where(fin(cap), np.minimum(np.abs(delta), np.where(fin(cap), cap, 0)),
                               np.where(reducing, np.abs(delta), 0.0))
            trade = np.sign(delta) * allowed
            b = cost.bps(trade, cost.capital * Vp, dv[i])
            cf = float((np.abs(trade) * b).sum() / 1e4)
            # costs are paid from equity: size fully-fillable trades so post-cost weights hit the target
            full_fill = np.abs(np.abs(delta) - allowed) <= 1e-12
            if cf > 0:
                adj = np.where(full_fill & tradable, target * (1 - cf) - h, trade)
                trade = adj
                b = cost.bps(trade, cost.capital * Vp, dv[i])
            c_asset = np.abs(trade) * b / 1e4
            cf = float(c_asset.sum())
            blocked = ~tradable & (np.abs(tgt_req - h) > 1e-9)
            partial = np.abs(delta) - allowed > 1e-9
            pend_mask = blocked | partial
            pending = bool(np.any(pend_mask))
            n_partial += int(np.any(partial))
            h = (h + trade) / (1 - cf)
            turn[i] = float(np.abs(trade).sum())
            cst[i] = cf * Vp / V0
            Vp = Vp * (1 - cf)
            last_target = tgt_req.copy()
        held[i] = h
        # 3) post-trade segment
        g2 = float(h @ r_post)
        a_post = Vp * h * r_post
        if 1 + g2 <= 0:
            ret[i], V = -1.0, 0.0
            held[i] = h
            break
        h = h * (1 + r_post) / (1 + g2)
        V = Vp * (1 + g2)
        bor = float(np.clip(-h, 0, None).sum()) * borrow_rate
        V *= 1 - bor
        ret[i] = V / V0 - 1
        gross[i] = (1 + g1) * (1 + g2) - 1
        pnl_pre[i] = a_pre
        pnl[i] = a_post - c_asset * (V0 * (1 + g1)) - np.clip(-h, 0, None) * borrow_rate * V0
        h_before[i] = h_pre_trade
    s_ret = pd.Series(ret, idx)
    active = np.abs(held).sum(axis=1) > 0
    first = idx[int(np.argmax(active))] if active.any() else idx[0]
    sl = slice(first, None)
    V_path = np.concatenate([[1.0], np.cumprod(1 + ret)[:-1]])
    trades, n_open = _closed_trades(held, pnl, V_path, pnl_pre, h_before)
    meta = {"engine_version": ENGINE_VERSION, "fill": fill, "cost_scenario": cost.scenario,
            "half_spread_bps": cost.half_spread_bps, "periods_per_year": P, "partial_fill_days": n_partial,
            "blocked_trades": n_blocked, "open_trades_at_end": n_open, "drift_band": drift_band,
            "execution_class": "executable" if fill != "close" else "exploratory_market_on_close"}
    return Result(name, s_ret.loc[sl], pd.Series(gross, idx).loc[sl], pd.DataFrame(held, idx, cols).loc[sl],
                  pd.Series(turn, idx).loc[sl], pd.Series(cst, idx).loc[sl], trades, params or {}, meta)


def _closed_trades(held: np.ndarray, pnl: np.ndarray, V_path: np.ndarray,
                   pnl_pre: np.ndarray | None = None, h_before: np.ndarray | None = None) -> tuple[pd.Series, int]:
    """Net closed-trade returns. A trade is a same-sign holding spell of one asset. Its P&L is the
    asset's pre-trade segment P&L from the bar after entry through the exit bar, plus post-trade P&L
    (incl. entry/exit costs and borrow) from the entry bar until the bar before exit, plus the exit
    bar's costs. On a sign flip the exit bar's pre-trade P&L goes to the old trade, its post-trade P&L
    to the new one (red team F4). The return is P&L divided by the capital actually committed: the
    entry fill plus every later purchase (scale-ins, partial fills), so they do not inflate it (F5).
    Price appreciation is not committed capital."""
    pre = pnl_pre if pnl_pre is not None else np.zeros_like(pnl)
    hb = h_before if h_before is not None else np.zeros_like(held)
    out, n_open = [], 0
    T, N = held.shape
    for j in range(N):
        s = np.sign(np.where(np.abs(held[:, j]) > 1e-9, held[:, j], 0))
        start, acc, peak = None, 0.0, 0.0
        for i in range(T):
            if start is not None:
                acc += pre[i, j]
                if s[i] != s[start]:              # exit (to flat or flipped) happens at this bar's fill
                    if s[i] == 0:
                        acc += pnl[i, j]          # exit costs (and nothing else: the position is flat)
                    out.append(acc / peak if peak > 0 else 0.0)
                    start = None
                else:
                    acc += pnl[i, j]
                    peak += max(abs(held[i, j]) - abs(hb[i, j]), 0.0) * V_path[i]   # added capital
            if start is None and s[i] != 0:
                start, acc = i, pnl[i, j]
                peak = abs(held[i, j]) * V_path[i] if s[i] != np.sign(hb[i, j]) else \
                    max(abs(held[i, j]) - abs(hb[i, j]), 0.0) * V_path[i] or abs(held[i, j]) * V_path[i]
        if start is not None:
            n_open += 1
    return pd.Series(out, dtype=float), n_open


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
    borrow = held.clip(upper=0).abs().sum(axis=1) * cost.short_borrow_bps_yr / 1e4 / periods_per_year(held.index)
    net = gross - c - borrow
    active = held.abs().sum(axis=1)
    first = active.gt(0).idxmax() if active.sum() > 0 else held.index[0]
    meta = {"engine_version": ENGINE_VERSION, "fill": session, "cost_scenario": cost.scenario,
            "half_spread_bps": cost.half_spread_bps, "periods_per_year": periods_per_year(held.index),
            "execution_class": "exploratory_same_print"}  # signal price == fill price
    net_trades = (held * r).stack() - 2 * cost.cost_rate(held.abs(), dv).stack()
    trades = net_trades[held.stack() != 0].reset_index(drop=True)
    return Result(name, net.loc[first:], gross.loc[first:], held.loc[first:], (2 * active).loc[first:],
                  c.loc[first:], trades, params or {}, meta)


def combine(results: dict[str, Result], alloc: pd.DataFrame) -> pd.Series:
    """Portfolio of strategy return streams with time-varying allocation (decided t, applied t+1)."""
    R = pd.DataFrame({k: v.returns for k, v in results.items()}).fillna(0)
    a = alloc.reindex(R.index).ffill().fillna(0).shift(1).fillna(0)
    return (R * a[R.columns]).sum(axis=1)
