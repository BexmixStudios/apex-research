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
from .backtest import CostModel, periods_per_year, run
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


CRITERIA.update({
    # engine v2 (docs/STATISTICAL_VALIDATION_STANDARD.md)
    "risk_max_dd_gate": -0.50,      # walk-forward max drawdown worse than this -> rejected_risk (class D)
    "pbo_min_configs": 4,           # PBO is NOT APPLICABLE below this grid size (selection risk is
                                    # covered by the DSR's global trial count); never expand grids for it
})
RISK_CLASSES = [(-0.20, "A"), (-0.35, "B"), (-0.50, "C")]   # else "D"
MANDATORY = ("wf_sharpe", "wf_psr", "dsr", "pbo", "spa", "spa_default", "bootstrap", "cost_stress", "fill_delay")
STRESS_GATE = {"crypto": "observed_stress", "default": "2x"}   # engine 2.1.0 (red team F6)


def risk_class(max_dd: float) -> str:
    for lim, c in RISK_CLASSES:
        if max_dd >= lim:
            return c
    return "D"


def _run(panel, strat, params, cost, fill, session="close_to_close"):
    w = REGISTRY[strat](panel, **params)
    return run(panel, w, cost, name=strat, params=params, fill=fill, session=session)


def _weights(panel, strat, params):
    return REGISTRY[strat](panel, **params).reindex(panel.close.index).reindex(columns=panel.close.columns)


def walk_forward(panel: Panel, strat: str, space: dict, cost: CostModel, train_years=5, test_years=1,
                 fill="next_open", objective="sharpe", session="close_to_close") -> tuple[pd.Series, list[dict], pd.DataFrame]:
    """Rolling walk-forward with a RECONSTRUCTED position path (AUD-004).
    For each test year the parameter set is chosen from train-window returns only (every parameter
    set's signals are causal, so full-history signal computation leaks nothing). The chosen sets'
    target weights are stitched chronologically into ONE weight path that is simulated once, so
    switching parameter sets at a boundary trades (and pays for) the actual position change, and
    portfolio state carries across boundaries. Returns (oos returns, choices, per-config returns R);
    the legacy concatenation is attached as oos.attrs['legacy_concat']."""
    params_list = grid(space)
    runs = {i: _run(panel, strat, p, cost, fill, session) for i, p in enumerate(params_list)}
    # start where the earliest configuration first holds a position (each Result already starts at
    # its first active bar): pre-activity warm-up bars are neither training nor out-of-sample data
    first_active = min((r.returns.index[0] for r in runs.values() if len(r.returns)), default=panel.close.index[0])
    R = pd.DataFrame({i: r.returns for i, r in runs.items()}).reindex(panel.close.index).fillna(0).loc[first_active:]
    idx = R.index
    start = idx[0] + pd.DateOffset(years=train_years)
    windows, chosen = [], []
    t = start
    while t < idx[-1]:
        t_end = t + pd.DateOffset(years=test_years)
        tr = R.loc[t - pd.DateOffset(years=train_years):t - pd.Timedelta(days=1)]
        te_idx = R.loc[t:t_end - pd.Timedelta(days=1)].index
        if len(te_idx) < 20:
            break
        score = tr.mean() / tr.std().replace(0, np.nan) if objective == "sharpe" else tr.mean()
        best = int(score.fillna(-np.inf).idxmax())
        windows.append((te_idx, best))
        chosen.append({"test_start": str(t.date()), **params_list[best]})
        t = t_end
    if not windows:
        return pd.Series(dtype=float), chosen, R
    legacy = pd.concat([R.loc[w, b] for w, b in windows])
    if session != "close_to_close":
        oos = legacy.copy()      # session strategies hold nothing overnight: no carried state
    else:
        cache = {}
        Wst = pd.DataFrame(0.0, index=panel.close.index, columns=panel.close.columns)
        for w_idx, b in windows:
            if b not in cache:
                cache[b] = _weights(panel, strat, params_list[b])
            Wst.loc[w_idx] = cache[b].loc[w_idx].fillna(0).values
        # the first window starts flat (entry is traded and charged); weights decided on the last
        # bar before the first window are zero
        sim = run(panel, Wst, cost, name=strat + "_wf", fill=fill, session=session)
        oos = sim.returns.reindex(panel.close.index).fillna(0).loc[windows[0][0][0]:windows[-1][0][-1]]
        oos.attrs["turnover_annual"] = float(sim.turnover.loc[oos.index[0]:].sum() / max(len(oos), 1)
                                             * periods_per_year(oos.index))
        oos.attrs["cost_drag_annual"] = float(sim.costs.loc[oos.index[0]:].sum() / max(len(oos), 1)
                                              * periods_per_year(oos.index))
        oos.attrs["weights_path"] = Wst
    oos.attrs["legacy_concat"] = legacy
    return oos, chosen, R


def _vol_matched_excess(oos: pd.Series, bench: pd.Series) -> pd.Series:
    """Strategy minus benchmark scaled to the strategy's realized volatility over the same bars, so
    neither leverage nor de-risking is credited as alpha (AUD-013/benchmark framework)."""
    b = bench.reindex(oos.index).fillna(0)
    sb, ss = b.std(), oos.std()
    k = ss / sb if sb > 0 else 0.0
    return oos - k * b


def _status(ok: bool | None, value=None, **kw) -> dict:
    st = "not_executed" if ok is None else ("pass" if ok else "fail")
    return {"status": st, "value": value, **kw}


def evaluate(hyp: dict, panel: Panel, holdout_start: str, n_trials_global: int,
             trial_sr_var: float | None, benchmark: pd.Series | None = None,
             open_holdout: bool = False, regime_labels: pd.Series | None = None,
             count_trials: bool = True, ledger=None, default_benchmark: pd.Series | None = None,
             previous_holdout_openings: int = 0) -> Evaluation:
    """count_trials=False marks a deterministic correction-driven replication of an already-counted
    grid (engine revision); its trials are already in n_trials_global and are not added again."""
    ev = Evaluation(hyp["id"])
    ac = hyp.get("asset_class", "etf")
    cost = CostModel.for_asset(ac, hyp.get("capital", 10_000))
    fill = hyp.get("fill", "next_open")
    session = hyp.get("session", "close_to_close")
    uni = panel.subset(hyp["universe_symbols"]) if hyp.get("universe_symbols") else panel
    P = periods_per_year(uni.close.index)
    research = uni.slice(end=pd.Timestamp(holdout_start) - pd.Timedelta(days=1))
    space = hyp.get("params", {})
    plist = grid(space)
    ev.n_trials = len(plist)
    n_counted = n_trials_global + (ev.n_trials if count_trials else 0)
    ev.overfit["n_trials_counted"] = n_counted
    tests = ev.overfit.setdefault("tests", {})

    # 1) SCREEN: cheapest test, research period, best of grid (penalized later by DSR)
    res = [_run(research, hyp["strategy"], p, cost, fill, session) for p in plist]
    srs = [stats.metrics(r.returns, r.trades, P) for r in res]
    ev.trial_sr = [s["sharpe"] / math.sqrt(P) for s in srs]
    b = int(np.argmax([s["sharpe"] for s in srs]))
    ev.best_params, ev.screen = plist[b], srs[b]
    ev.screen["execution"] = res[b].meta
    if srs[b]["sharpe"] < CRITERIA["screen_sharpe"]:
        ev.stage, ev.reasons = "rejected_screen", [f"best research Sharpe {srs[b]['sharpe']:.2f} < {CRITERIA['screen_sharpe']}"]
        return ev
    n_rebal = int((res[b].turnover > 0.005).sum())
    ev.screen["n_rebalances"] = n_rebal
    if n_rebal < CRITERIA["screen_min_trades"]:
        ev.stage, ev.reasons = "rejected_screen", [f"only {n_rebal} rebalancing trades"]
        return ev

    # 2) WALK-FORWARD on research period (reconstructed position path)
    train_years = hyp.get("train_years", 3 if ac == "crypto" else 5)  # pre-registered
    oos, chosen, R = walk_forward(research, hyp["strategy"], space, cost, train_years=train_years, fill=fill,
                                  session=session)
    ev.wf_returns = oos
    if len(oos) < CRITERIA["wf_min_years"] * P * 0.95:
        ev.stage, ev.reasons = "rejected_wf", [f"walk-forward too short ({len(oos)} days)"]
        return ev
    m = stats.metrics(oos, periods=P)
    m.update(stats.drawdown_stats(oos))
    m["psr"] = stats.psr(oos)
    m["params_by_year"] = chosen
    m["param_stability"] = _stability(chosen)
    leg = oos.attrs.get("legacy_concat")
    if leg is not None and len(leg):
        lm = stats.metrics(leg, periods=P)
        m["legacy_concat_sharpe"], m["legacy_concat_cagr"] = lm["sharpe"], lm["cagr"]
    m["turnover_annual"] = oos.attrs.get("turnover_annual")
    m["cost_drag_annual"] = oos.attrs.get("cost_drag_annual")
    m["risk_class"] = risk_class(m["max_dd"])
    ev.wf = m

    # cost stress (reported; AUD-005): same stitched weights, other cost scenarios
    stress = {}
    Wst = oos.attrs.get("weights_path")
    if Wst is not None:
        scen = ["optimistic", "intermediate", "observed_stress", "severe_stress"] if ac == "crypto" else ["1x", "2x", "3x"]
        for sc in scen:
            r_sc = run(research, Wst, CostModel.for_asset(ac, hyp.get("capital", 10_000), scenario=sc),
                       fill=fill).returns.reindex(oos.index).fillna(0)
            ms = stats.metrics(r_sc, periods=P)
            stress[sc] = {"cagr": ms["cagr"], "sharpe": ms["sharpe"], "max_dd": ms["max_dd"]}
    ev.overfit["cost_stress"] = stress
    gate_sc = STRESS_GATE["crypto" if ac == "crypto" else "default"]
    delay = None
    if Wst is not None:
        # fill-delay stress (F9): one bar later than the base fill (crypto daily open ~= signal close)
        r_d = run(research, Wst, cost, fill="next_close").returns.reindex(oos.index).fillna(0)
        md = stats.metrics(r_d, periods=P)
        delay = {"fill": "next_close", "cagr": md["cagr"], "sharpe": md["sharpe"], "max_dd": md["max_dd"]}
    ev.overfit["fill_delay_stress"] = delay

    # 3) OVERFITTING / MULTIPLE TESTING (fail closed: a missing mandatory result is a failure)
    ev.overfit["dsr"] = stats.dsr(oos, n_counted, trial_sr_var)
    if R.shape[1] >= CRITERIA["pbo_min_configs"]:
        ev.overfit.update(stats.pbo_cscv(R))
    else:
        ev.overfit["pbo"] = float("nan")
    ev.overfit["autocorr_lag1"] = float(oos.autocorr(1)) if len(oos) > 3 else float("nan")
    dflt = default_benchmark if default_benchmark is not None else benchmark
    if dflt is not None:
        ev.overfit["spa_p_default_benchmark"] = stats.spa_test(_vol_matched_excess(oos, dflt).to_frame("s"),
                                                               n_boot=1000)["spa_p"]
    if benchmark is not None:
        ev.overfit.update(stats.spa_test(_vol_matched_excess(oos, benchmark).to_frame("s"), n_boot=1000))
        raw = stats.spa_test((oos - benchmark.reindex(oos.index).fillna(0)).to_frame("s"), n_boot=500)
        ev.overfit["spa_p_raw_return"] = raw["spa_p"]          # v1 definition, diagnostic only
        bm = stats.metrics(benchmark.reindex(oos.index).fillna(0), periods=P)
        ev.overfit["benchmark_sharpe"], ev.overfit["benchmark_cagr"] = bm["sharpe"], bm["cagr"]
    ev.bootstrap = stats.bootstrap(oos, n_boot=500, periods=P)
    ev.bootstrap.update({k: v for k, v in stats.risk_of_ruin(oos, years=1, threshold=0.5, n_boot=500, periods=P).items()
                         if k.startswith("p_")})
    if regime_labels is not None:
        from .regime import performance_by_regime
        ev.regimes = performance_by_regime(oos, regime_labels)

    fin = lambda x: x is not None and np.isfinite(x)  # noqa: E731
    tests["wf_sharpe"] = _status(m["sharpe"] >= CRITERIA["wf_sharpe"], m["sharpe"])
    tests["wf_psr"] = _status(m["psr"] >= CRITERIA["wf_psr"], m["psr"])
    d_ = ev.overfit["dsr"]
    tests["dsr"] = _status(d_ >= CRITERIA["dsr"] if fin(d_) else False, d_)
    pbo = ev.overfit.get("pbo")
    if R.shape[1] < CRITERIA["pbo_min_configs"]:
        tests["pbo"] = {"status": "not_applicable", "value": None,
                        "rule": f"grid of {R.shape[1]} < {CRITERIA['pbo_min_configs']} configs; DSR carries selection risk"}
    elif fin(pbo):
        tests["pbo"] = _status(pbo <= CRITERIA["pbo_max"], pbo)
    else:
        tests["pbo"] = {"status": "insufficient_data", "value": None}
    sp = ev.overfit.get("spa_p")
    if benchmark is None:
        tests["spa"] = {"status": "not_executed", "value": None, "rule": "no benchmark"}
    elif fin(sp):
        tests["spa"] = _status(sp <= CRITERIA["spa_p_max"], sp, benchmark="volatility-matched")
    else:
        tests["spa"] = {"status": "insufficient_data", "value": None}
    spd = ev.overfit.get("spa_p_default_benchmark")
    tests["spa_default"] = (_status(spd <= CRITERIA["spa_p_max"], spd, benchmark="asset-class default, vol-matched")
                            if fin(spd) else {"status": "not_executed" if dflt is None else "insufficient_data"})
    st_ = stress.get(gate_sc)
    tests["cost_stress"] = (_status(st_["sharpe"] >= CRITERIA["wf_sharpe"], st_["sharpe"], scenario=gate_sc)
                            if st_ else {"status": "not_applicable" if session != "close_to_close" else "not_executed"})
    tests["fill_delay"] = (_status(delay["sharpe"] >= CRITERIA["wf_sharpe"], delay["sharpe"]) if delay
                           else {"status": "not_applicable" if session != "close_to_close" else "not_executed"})
    bp = ev.bootstrap.get("cagr_p05")
    tests["bootstrap"] = _status(bp >= CRITERIA["boot_cagr_p05"], bp) if fin(bp) else {"status": "insufficient_data"}

    fails = []
    labels = {"wf_sharpe": lambda v: f"WF Sharpe {v:.2f} < {CRITERIA['wf_sharpe']}",
              "wf_psr": lambda v: f"WF PSR {v:.2f} < {CRITERIA['wf_psr']}",
              "dsr": lambda v: f"DSR {v:.2f} < {CRITERIA['dsr']} after {n_counted} trials",
              "pbo": lambda v: f"PBO {v:.2f} > {CRITERIA['pbo_max']}",
              "spa": lambda v: f"SPA p={v:.2f}: does not beat the volatility-matched benchmark",
              "spa_default": lambda v: f"SPA p={v:.2f} vs the asset-class default benchmark (vol-matched)",
              "cost_stress": lambda v: f"Sharpe {v:.2f} under the {gate_sc} cost scenario < {CRITERIA['wf_sharpe']}",
              "fill_delay": lambda v: f"Sharpe {v:.2f} with fills one bar later < {CRITERIA['wf_sharpe']}",
              "bootstrap": lambda v: f"bootstrap 5th-pct CAGR {v:.1%} < 0"}
    for k in MANDATORY:
        t_ = tests[k]
        if t_["status"] == "fail":
            fails.append(labels[k](t_["value"]))
        elif t_["status"] not in ("pass", "not_applicable"):
            fails.append(f"{k}: {t_['status']} (mandatory test missing -> fail closed)")
    if fails:
        ev.stage, ev.reasons = "rejected_validation", fails
        return ev
    if m["max_dd"] < CRITERIA["risk_max_dd_gate"]:
        ev.stage = "rejected_risk"
        ev.reasons = [f"risk class D: walk-forward max drawdown {m['max_dd']:.1%} worse than {CRITERIA['risk_max_dd_gate']:.0%}"]
        return ev
    xc = res[b].meta.get("execution_class", "executable")
    if xc == "exploratory_market_on_close" and hyp.get("pre_close_signal"):
        xc = "executable"
    if xc.startswith("exploratory"):
        ev.stage = "exploratory_only"
        ev.reasons = ["signal and fill use the same price print: not executable as tested"]
        return ev
    if hyp.get("survivorship_biased"):
        ev.stage = "validated_wf_biased"
        ev.reasons = ["survivorship-biased universe: needs point-in-time constituents before holdout/paper"]
        return ev
    ev.stage = "validated_wf"

    # 4) HISTORICAL HOLDOUT (pseudo-holdout: designers have lived through 2023+; every opening is
    # logged in the append-only ledger; the decisive test is prospective paper trading)
    if open_holdout and previous_holdout_openings > 0:
        ev.reasons = [f"historical holdout already opened {previous_holdout_openings}x: not reopened; "
                      "prospective paper trading is the only remaining test (owner review required)"]
        ev.holdout = {"status": "previously_opened", "openings": previous_holdout_openings}
        return ev
    if open_holdout:
        if ledger is not None:
            ledger(hyp, ev.best_params)
        r = _run(uni, hyp["strategy"], ev.best_params, cost, fill, session).returns.loc[holdout_start:]
        hm = stats.metrics(r, periods=P)
        hm["psr"] = stats.psr(r)
        reg = str(hyp.get("registered", ""))
        hm["holdout_class"] = ("pseudo_historical (registered after holdout start)"
                               if not reg or reg >= str(holdout_start) else "historical")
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
            ev.stage = "validated_holdout"  # eligible for prospective paper trading (Tier 4)
    return ev


def _stability(chosen: list[dict]) -> float:
    """Share of walk-forward years that kept the most common parameter set (1 = perfectly stable)."""
    if not chosen:
        return float("nan")
    keys = [tuple((k, v) for k, v in c.items() if k != "test_start") for c in chosen]
    return max(keys.count(k) for k in set(keys)) / len(keys)
