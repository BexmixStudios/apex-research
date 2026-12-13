"""One scheduled research cycle.

1 retrieve hypotheses  2 prioritize  3 run the top feasible experiments within a time budget
4 record pass/fail  5 significance  6 overfitting checks  7 follow-up hypotheses
8 leaderboard  9 portfolio study, paper trading, degradation  10 report + next queue
"""
from __future__ import annotations

import json
import time
from datetime import date

import numpy as np
import pandas as pd

from . import paper, portfolio, registry, report, stats
from .data import Panel, load_panel
from .backtest import ENGINE_VERSION
from .regime import breadth, mixture_regime, regime_accuracy, rule_regime
from .validation import evaluate

FOLLOWUP_MAP = {  # if a hypothesis passes, test the same idea where it should also work
    "global_assets": ["us_sectors"], "us_sectors": ["global_assets"], "crypto": [],
    "leveraged": [], "megacap_stocks": ["us_sectors"],
}


def cycle(panel: Panel | None = None, budget_s: float = 1500, max_experiments: int = 12,
          hyps: list | None = None, uni_cfg: dict | None = None, open_holdout: bool = True) -> dict:
    t0 = time.time()
    uni_cfg_, hyps_ = registry.load_config()
    uni_cfg, hyps = uni_cfg or uni_cfg_, hyps or hyps_
    state = registry.load_state()
    if panel is None:
        panel = load_panel()
        from .altdata import load_funding
        panel.meta["funding"] = load_funding()
    holdout = uni_cfg["holdout_start"]
    have = set(panel.close.columns)

    # benchmark + regimes (computed from market proxy available)
    mkt = "SPY" if "SPY" in have else panel.close.columns[0]
    mpanel = panel.subset([c for c in panel.close.columns if not c.endswith("-USD")] or [mkt])
    m_close = mpanel.close[mkt].dropna()
    labels = rule_regime(m_close)
    regime_info = {"production": "rule", "rule": regime_accuracy(labels, m_close)}
    try:
        mix = mixture_regime(m_close, breadth(mpanel.close).reindex(m_close.index), refit=126)
        regime_info["challenger_mixture"] = regime_accuracy(mix, m_close)
        if regime_info["challenger_mixture"]["vol_separation"] > regime_info["rule"]["vol_separation"] * 1.1:
            regime_info["production"] = "mixture"
            labels = mix
    except Exception as e:  # noqa: BLE001
        regime_info["challenger_error"] = str(e)
    regime_info["current"] = str(labels.dropna().iloc[-1])
    bench = mpanel.returns[mkt]
    benches = {"etf": bench, "stock": bench, "smallcap": bench}
    if "BTC-USD" in have:  # crypto strategies must beat simply holding bitcoin
        benches["crypto"] = panel.subset(["BTC-USD"]).returns["BTC-USD"]

    ran = []
    for h in registry.queue(hyps, state):
        if len(ran) >= max_experiments or time.time() - t0 > budget_s:
            break
        if not set(h["universe_symbols"]) & have:
            continue
        h = dict(h, universe_symbols=[s for s in h["universe_symbols"] if s in have])
        sr_var = float(np.var(state["trial_sr"])) if len(state["trial_sr"]) > 10 else None
        b, bname = _benchmark(h, panel, benches)
        hv = registry.hypothesis_version(h)
        pend = state.setdefault("replication_pending", {}).get(h["id"])
        replication = bool(pend and pend.get("hypothesis_version") == hv)
        t1 = time.time()
        try:
            dflt = benches.get(h["asset_class"])
            n_open = sum(o["id"] == h["id"] for o in state.get("holdout_openings", []))
            ev = evaluate(h, panel, holdout, state["total_trials"], sr_var, b, default_benchmark=dflt,
                          previous_holdout_openings=n_open,
                          open_holdout=open_holdout, regime_labels=labels, count_trials=not replication,
                          ledger=lambda hh, pp: registry.record_holdout_access(hh, pp, ENGINE_VERSION))
        except Exception as e:  # noqa: BLE001
            registry.log_experiment({"hypothesis_id": h["id"], "stage": "error", "error": repr(e)})
            state["status"][h["id"]] = "error"
            continue
        if not replication:
            state["total_trials"] += ev.n_trials
            state["trial_sr"] += [x for x in ev.trial_sr if np.isfinite(x)]
        state["replication_pending"].pop(h["id"], None)
        state.setdefault("engine_versions", {})[h["id"]] = ENGINE_VERSION
        if ev.holdout:
            state["holdout_openings"].append({"id": h["id"], "date": str(date.today())})
        state["status"][h["id"]] = ev.stage
        state.setdefault("tested_on", {})[h["id"]] = str(date.today())
        fam = state["family_results"].setdefault(h["family"], {"pass": 0, "fail": 0})
        fam["pass" if ev.stage.startswith("validated") else "fail"] += 1
        rec = {"hypothesis_id": h["id"], "hypothesis_version": hv, "engine_version": ENGINE_VERSION,
               "git_sha": registry.git_sha(), "attribution": h.get("attribution", "claude"),
               "registered": str(h.get("registered", "")), "replication": replication,
               "replication_of_stage": (pend or {}).get("previous_stage"),
               "trials_added": 0 if replication else ev.n_trials, "benchmark": bname,
               "fill": h.get("fill", "next_open"), "cost_model": (ev.screen.get("execution") or {}).get("cost_scenario"),
               "holdout_status": "opened" if ev.holdout else "sealed",
               "red_team_status": "not_reviewed", "promotion_status": ev.stage,
               "family": h["family"], "universe": h["universe"],
               "strategy": h["strategy"], "stage": ev.stage, "reasons": ev.reasons,
               "n_trials": ev.n_trials, "total_trials_after": state["total_trials"],
               "best_params": ev.best_params, "screen": ev.screen,
               "wf": {k: v for k, v in ev.wf.items() if k != "params_by_year"},
               "wf_params_by_year": ev.wf.get("params_by_year"), "overfit": ev.overfit,
               "bootstrap": ev.bootstrap, "holdout": ev.holdout, "regimes": ev.regimes,
               "survivorship_biased": h["survivorship_biased"], "seconds": round(time.time() - t1, 1),
               "data": panel.meta.get("source")}
        if h.get("comparators") and ev.wf_returns is not None and len(ev.wf_returns):
            rec["comparators"] = _comparators(h, panel, benches, ev.wf_returns)
        registry.log_experiment(rec)
        if ev.wf_returns is not None and len(ev.wf_returns):
            p = registry.RES / "streams"
            p.mkdir(exist_ok=True)
            pd.Series(ev.wf_returns.values, index=ev.wf_returns.index, name="r").to_frame().to_parquet(
                p / f"{h['id']}.parquet")
        if ev.stage in ("validated_wf", "validated_holdout"):
            for u in FOLLOWUP_MAP.get(h["universe"], []):
                registry.register_followup(h, u, {x["id"] for x in hyps})
        if ev.stage == "validated_holdout":
            state["promoted"][h["id"]] = {"params": ev.best_params, "since": str(date.today())}
            state["status"][h["id"]] = "paper_trading"
        ran.append(rec)

    # paper trading + degradation for promoted strategies
    paper_out = {}
    for hid, info in state["promoted"].items():
        h = next((x for x in hyps if x["id"] == hid), None)
        if not h:
            continue
        fwd = paper.update(hid, h, info["params"], panel, info["since"])
        f = registry.RES / "streams" / f"{hid}.parquet"
        wf = pd.read_parquet(f)["r"] if f.exists() else pd.Series(dtype=float)
        deg = paper.degradation(fwd, wf)
        paper_out[hid] = deg | {"forward_metrics": stats.metrics(fwd) if len(fwd) > 5 else {}}
        if deg.get("status") == "degraded":
            state["status"][hid] = "degraded"

    # portfolio study across validated streams; exploratory study across all WF streams
    streams = _streams([k for k, v in state["status"].items() if v in ("validated_wf", "paper_trading")])
    explore = _streams(None)
    port = {"validated": portfolio.study(streams) if len(streams) >= 1 else {},
            "exploratory_all_wf_streams": portfolio.study(explore) if len(explore) >= 2 else {}}

    state["cycles"] += 1
    registry.save_state(state)
    summary = {"date": str(date.today()), "ran": [r["hypothesis_id"] + ":" + r["stage"] for r in ran],
               "regime": regime_info, "paper": paper_out, "portfolio": port,
               "next_queue": [h["id"] for h in registry.queue(hyps, state)][:10],
               "seconds": round(time.time() - t0, 1)}
    (registry.RES / "last_cycle.json").write_text(json.dumps(summary, indent=1, default=str))
    report.write(state, hyps, summary)
    return summary


def _benchmark(h: dict, panel: Panel, benches: dict):
    """Per-hypothesis benchmark: explicit `benchmark` field (symbol, 'equal_weight' universe
    buy-and-hold, or 'cash'), else the asset-class default (SPY; BTC for crypto)."""
    spec = h.get("benchmark")
    if spec is None:
        return benches.get(h["asset_class"]), ("BTC-USD" if h["asset_class"] == "crypto" and "crypto" in benches else "SPY")
    syms = [s for s in h["universe_symbols"] if s in panel.close.columns]
    if spec == "equal_weight":
        sub = panel.subset(syms)
        return sub.returns.mean(axis=1).fillna(0), "equal_weight_universe"
    if spec == "cash":
        if not h.get("allow_cash_benchmark"):
            raise ValueError(f"{h['id']}: a cash benchmark needs allow_cash_benchmark (red team F7)")
        idx = panel.subset(syms).close.index
        return pd.Series(0.0, index=idx), "cash"
    if spec in panel.close.columns:
        sub = panel.subset([spec])
        return sub.returns[spec].fillna(0), spec
    raise ValueError(f"unknown benchmark {spec} for {h['id']}")


def _comparators(h: dict, panel: Panel, benches: dict, oos: pd.Series) -> dict:
    """Diagnostic comparisons over the same out-of-sample bars (not gates)."""
    from . import stats as st_
    P = 365 if h["asset_class"] == "crypto" else 252
    out = {"strategy": {k: st_.metrics(oos, periods=P)[k] for k in ("cagr", "sharpe", "max_dd")}}
    for spec in h["comparators"]:
        try:
            if str(spec).startswith("stream:"):
                f = registry.RES / "streams" / f"{spec[7:]}.parquet"
                if not f.exists():
                    out[spec] = "unavailable (not yet run under this engine)"
                    continue
                s_ = pd.read_parquet(f)["r"]
            else:
                s_, _ = _benchmark(dict(h, benchmark=spec), panel, benches)
            s_ = s_.reindex(oos.index).fillna(0)
            out[spec] = {k: st_.metrics(s_, periods=P)[k] for k in ("cagr", "sharpe", "max_dd")}
        except Exception as e:  # noqa: BLE001
            out[spec] = f"error: {e!r}"[:120]
    return out


def _streams(ids):
    d = registry.RES / "streams"
    out = {}
    if not d.exists():
        return out
    for f in d.glob("*.parquet"):
        if ids is None or f.stem in ids:
            out[f.stem] = pd.read_parquet(f)["r"]
    return out
