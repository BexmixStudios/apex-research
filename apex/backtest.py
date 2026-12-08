"""Vectorized portfolio backtester with transaction-cost, slippage and liquidity models.

Timing convention (the main look-ahead guard): a strategy returns target weights
computed from data up to and including the close of day t. Those weights are
traded at the close of t, or the next open when fill='next_open', and earn
returns from t+1 onward. The backtester shifts the weights itself, so strategy
code never has to and cannot accidentally use same-bar returns.
"""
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
