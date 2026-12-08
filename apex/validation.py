"""Validation pipeline: screen -> walk-forward -> overfitting tests -> locked holdout.

Data split per universe (fixed in config, never moved by the optimizer):
  research period  = everything before HOLDOUT_START (used for screening + walk-forward)
  holdout period   = HOLDOUT_START .. end (opened once per hypothesis, at promotion time;
                     every opening is counted and logged)
Forward (paper) performance accumulates after the strategy is registered.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import stats
from .backtest import CostModel, run
from .data import Panel
from .strategies import REGISTRY


def grid(space: dict) -> list[dict]:
    if not space:
        return [{}]
    keys = list(space)
    return [dict(zip(keys, v)) for v in itertools.product(*[space[k] for k in keys])]


@dataclass
class Evaluation:
    hypothesis_id: str
    stage: str = "registered"
    reasons: list[str] = field(default_factory=list)
    best_params: dict = field(default_factory=dict)
    n_trials: int = 0
    screen: dict = field(default_factory=dict)
    wf: dict = field(default_factory=dict)
    holdout: dict = field(default_factory=dict)
    overfit: dict = field(default_factory=dict)
    bootstrap: dict = field(default_factory=dict)
    regimes: dict = field(default_factory=dict)
    wf_returns: pd.Series | None = None
    trial_sr: list = field(default_factory=list)


CRITERIA = {
    # screen (cheap, research period only)
    "screen_sharpe": 0.4, "screen_min_trades": 20,
    # walk-forward out-of-sample (concatenated test windows)
    "wf_sharpe": 0.5, "wf_psr": 0.90, "wf_min_years": 3,
    # multiple-testing aware
    "dsr": 0.90, "pbo_max": 0.5, "spa_p_max": 0.10,
    # bootstrap downside
    "boot_cagr_p05": 0.0,
    # locked holdout
    "holdout_sharpe": 0.3, "holdout_vs_bench": 0.3,  # may not trail the benchmark's Sharpe by more
}


def _run(panel, strat, params, cost, fill, session="close_to_close"):
    w = REGISTRY[strat](panel, **params)
    return run(panel, w, cost, name=strat, params=params, fill=fill, session=session)


def walk_forward(panel: Panel, strat: str, space: dict, cost: CostModel, train_years=5, test_years=1,
                 fill="close", objective="sharpe", session="close_to_close") -> tuple[pd.Series, list[dict], pd.DataFrame]:
    """Anchored-start rolling walk-forward. For each test year, pick params by train-window
    objective, then record the test-window returns. Full-history signals are computed once per
    param set (strategies are causal), so selection uses only train-window returns."""
    params_list = grid(space)
    full = {i: _run(panel, strat, p, cost, fill, session).returns for i, p in enumerate(params_list)}
    R = pd.DataFrame(full).fillna(0)
    idx = R.index
    start = idx[0] + pd.DateOffset(years=train_years)
    oos, chosen = [], []
    t = start
    while t < idx[-1]:
        t_end = t + pd.DateOffset(years=test_years)
        tr = R.loc[t - pd.DateOffset(years=train_years):t - pd.Timedelta(days=1)]
        te = R.loc[t:t_end - pd.Timedelta(days=1)]
        if len(te) < 20:
            break
        score = tr.mean() / tr.std().replace(0, np.nan) if objective == "sharpe" else tr.mean()
        best = int(score.fillna(-np.inf).idxmax())
        oos.append(te[best])
        chosen.append({"test_start": str(t.date()), **params_list[best]})
        t = t_end
    return (pd.concat(oos) if oos else pd.Series(dtype=float)), chosen, R


def evaluate(hyp: dict, panel: Panel, holdout_start: str, n_trials_global: int,
             trial_sr_var: float | None, benchmark: pd.Series | None = None,
             open_holdout: bool = False, regime_labels: pd.Series | None = None) -> Evaluation:
    ev = Evaluation(hyp["id"])
    cost = CostModel.for_asset(hyp.get("asset_class", "etf"), hyp.get("capital", 10_000))
    fill = hyp.get("fill", "close")
    session = hyp.get("session", "close_to_close")
    P = 365 if hyp.get("asset_class") == "crypto" else 252
    uni = panel.subset(hyp["universe_symbols"]) if hyp.get("universe_symbols") else panel
    research = uni.slice(end=pd.Timestamp(holdout_start) - pd.Timedelta(days=1))
    space = hyp.get("params", {})
    plist = grid(space)
    ev.n_trials = len(plist)

    # 1) SCREEN: cheapest test, research period, best of grid (penalized later by DSR)
    res = [_run(research, hyp["strategy"], p, cost, fill, session) for p in plist]
    srs = [stats.metrics(r.returns, r.trades, P) for r in res]
    ev.trial_sr = [s["sharpe"] / math.sqrt(P) for s in srs]
    b = int(np.argmax([s["sharpe"] for s in srs]))
    ev.best_params, ev.screen = plist[b], srs[b]
    if srs[b]["sharpe"] < CRITERIA["screen_sharpe"]:
        ev.stage, ev.reasons = "rejected_screen", [f"best research Sharpe {srs[b]['sharpe']:.2f} < {CRITERIA['screen_sharpe']}"]
        return ev
    n_rebal = int((res[b].turnover > 0.005).sum())
    ev.screen["n_rebalances"] = n_rebal
    if n_rebal < CRITERIA["screen_min_trades"]:
        ev.stage, ev.reasons = "rejected_screen", [f"only {n_rebal} rebalancing trades"]
        return ev

    # 2) WALK-FORWARD on research period
    train_years = hyp.get("train_years", 3 if hyp.get("asset_class") == "crypto" else 5)  # pre-registered
    oos, chosen, R = walk_forward(research, hyp["strategy"], space, cost, train_years=train_years, fill=fill,
                                  session=session)
    ev.wf_returns = oos
    if len(oos) < CRITERIA["wf_min_years"] * P * 0.95:
        ev.stage, ev.reasons = "rejected_wf", [f"walk-forward too short ({len(oos)} days)"]
        return ev
    m = stats.metrics(oos, periods=P)
    m["psr"] = stats.psr(oos)
    m["params_by_year"] = chosen
    m["param_stability"] = _stability(chosen)
    ev.wf = m

    # 3) OVERFITTING / MULTIPLE TESTING
    ev.overfit["dsr"] = stats.dsr(oos, n_trials_global + ev.n_trials, trial_sr_var)
    ev.overfit["n_trials_counted"] = n_trials_global + ev.n_trials
    ev.overfit.update(stats.pbo_cscv(R) if R.shape[1] >= 4 else {"pbo": float("nan")})
    if benchmark is not None:
        ex = pd.DataFrame({"s": oos - benchmark.reindex(oos.index).fillna(0)})
        ev.overfit.update(stats.spa_test(ex, n_boot=500))
    ev.bootstrap = stats.bootstrap(oos, n_boot=500, periods=P)
    if regime_labels is not None:
        from .regime import performance_by_regime
        ev.regimes = performance_by_regime(oos, regime_labels)

    fails = []
    if m["sharpe"] < CRITERIA["wf_sharpe"]:
        fails.append(f"WF Sharpe {m['sharpe']:.2f} < {CRITERIA['wf_sharpe']}")
    if m["psr"] < CRITERIA["wf_psr"]:
        fails.append(f"WF PSR {m['psr']:.2f} < {CRITERIA['wf_psr']}")
    if ev.overfit["dsr"] < CRITERIA["dsr"]:
        fails.append(f"DSR {ev.overfit['dsr']:.2f} < {CRITERIA['dsr']} after {ev.overfit['n_trials_counted']} trials")
    pbo = ev.overfit.get("pbo")
    if pbo is not None and np.isfinite(pbo) and pbo > CRITERIA["pbo_max"]:
        fails.append(f"PBO {pbo:.2f} > {CRITERIA['pbo_max']}")
    sp = ev.overfit.get("spa_p")
    if sp is not None and np.isfinite(sp) and sp > CRITERIA["spa_p_max"]:
        fails.append(f"SPA p={sp:.2f}: does not beat benchmark")
    if ev.bootstrap["cagr_p05"] < CRITERIA["boot_cagr_p05"]:
        fails.append(f"bootstrap 5th-pct CAGR {ev.bootstrap['cagr_p05']:.1%} < 0")
    if fails:
        ev.stage, ev.reasons = "rejected_validation", fails
        return ev
    if hyp.get("survivorship_biased"):
        ev.stage = "validated_wf_biased"
        ev.reasons = ["survivorship-biased universe: needs point-in-time constituents before holdout/paper"]
        return ev
    ev.stage = "validated_wf"

    # 4) LOCKED HOLDOUT (opened only when asked; each opening is logged by the caller)
    if open_holdout:
        ho = uni.slice(start=holdout_start)
        warm = uni.slice(start=pd.Timestamp(holdout_start) - pd.DateOffset(years=2))
        r = _run(warm, hyp["strategy"], ev.best_params, cost, fill, session).returns.loc[holdout_start:]
        hm = stats.metrics(r, periods=P)
        hm["psr"] = stats.psr(r)
        bm = stats.metrics(benchmark.reindex(r.index).fillna(0), periods=P) if benchmark is not None else None
        if bm:
            hm["benchmark_cagr"], hm["benchmark_sharpe"] = bm["cagr"], bm["sharpe"]
        ev.holdout = hm
        if hm["sharpe"] < CRITERIA["holdout_sharpe"]:
            ev.stage, ev.reasons = "rejected_holdout", [f"holdout Sharpe {hm['sharpe']:.2f}"]
        elif bm and hm["sharpe"] < bm["sharpe"] - CRITERIA["holdout_vs_bench"]:
            ev.stage, ev.reasons = "rejected_holdout", [
                f"holdout Sharpe {hm['sharpe']:.2f} vs benchmark {bm['sharpe']:.2f} (CAGR {hm['cagr']:.1%} vs {bm['cagr']:.1%})"]
        else:
            ev.stage = "validated_holdout"  # eligible for paper trading
    return ev


def _stability(chosen: list[dict]) -> float:
    """Share of walk-forward years that kept the most common parameter set (1 = perfectly stable)."""
    if not chosen:
        return float("nan")
    keys = [tuple((k, v) for k, v in c.items() if k != "test_start") for c in chosen]
    return max(keys.count(k) for k in set(keys)) / len(keys)
