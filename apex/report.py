"""Leaderboard and executive report (Markdown + CSV + JSON). Simulated results only."""
from __future__ import annotations

import json
from datetime import date

import pandas as pd

from . import registry

TARGETS = {"benchmark_4pct": 0.04, "primary_5pct": 0.05, "superior_7_5pct": 0.075,
           "exceptional_10pct": 0.10, "experimental_15pct": 0.15}


def leaderboard() -> pd.DataFrame:
    if not registry.EXP.exists():
        return pd.DataFrame()
    rows = [json.loads(l) for l in registry.EXP.read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r.get("stage") not in ("error", "requeued")]
    latest = {}
    for r in rows:
        latest[r["hypothesis_id"]] = r  # most recent experiment per hypothesis
    out = []
    for hid, r in latest.items():
        s, w, h, o, b = (r.get(k) or {} for k in ("screen", "wf", "holdout", "overfit", "bootstrap"))
        out.append({
            "id": hid, "family": r.get("family"), "universe": r.get("universe"), "stage": r.get("stage"),
            "hist_cagr": s.get("cagr"), "hist_sharpe": s.get("sharpe"),
            "oos_cagr": w.get("cagr"), "oos_monthly": w.get("monthly"), "oos_sharpe": w.get("sharpe"),
            "oos_sortino": w.get("sortino"), "oos_calmar": w.get("calmar"), "oos_max_dd": w.get("max_dd"),
            "psr": w.get("psr"), "dsr": o.get("dsr"), "pbo": o.get("pbo"), "spa_p": o.get("spa_p"),
            "holdout_cagr": h.get("cagr"), "holdout_sharpe": h.get("sharpe"),
            "profit_factor": s.get("profit_factor"), "expectancy": s.get("expectancy"),
            "n_trades": s.get("n_trades"), "n_obs": w.get("n_obs") or s.get("n_obs"),
            "boot_cagr_p05": b.get("cagr_p05"), "p_dd50": b.get("p_drawdown_50"),
            "trials": r.get("n_trials"), "biased": r.get("survivorship_biased"),
            "engine_version": r.get("engine_version", "1.x"), "attribution": r.get("attribution", "claude"),
            "risk_class": w.get("risk_class"), "turnover_annual": w.get("turnover_annual"),
            "cost_drag_annual": w.get("cost_drag_annual"), "spa_p_raw_return": o.get("spa_p_raw_return"),
            "benchmark": r.get("benchmark"), "p_capital_impaired_50_1y": b.get("p_capital_impairment"),
            "stress_sharpe": "; ".join(f"{k}:{v['sharpe']:.2f}" for k, v in (o.get("cost_stress") or {}).items()),
            "replication": r.get("replication"), "red_team": r.get("red_team_status", "not_reviewed"),
            "why": "; ".join(r.get("reasons") or []),
        })
    df = pd.DataFrame(out)
    order = {s: i for i, s in enumerate(reversed(registry.STAGE_ORDER))}
    df["_o"] = df["stage"].map(order).fillna(99)
    return df.sort_values(["_o", "oos_sharpe", "hist_sharpe"], ascending=[True, False, False]).drop(columns="_o")


def engine_comparison() -> pd.DataFrame:
    """Original (engine 1.x) vs corrected (engine 2.x) result for every hypothesis run under both."""
    if not registry.EXP.exists():
        return pd.DataFrame()
    rows = [json.loads(l) for l in registry.EXP.read_text().splitlines() if l.strip()]
    rows = [r for r in rows if r.get("stage") not in ("error", "requeued")]
    v1, v2 = {}, {}
    for r in rows:
        (v2 if str(r.get("engine_version", "1")).startswith("2") else v1)[r["hypothesis_id"]] = r
    out = []
    for hid in sorted(set(v1) & set(v2)):
        a, b = v1[hid], v2[hid]
        wa, wb = a.get("wf") or {}, b.get("wf") or {}
        out.append({"id": hid, "v2_engine": b.get("engine_version"), "v1_stage": a.get("stage"), "v2_stage": b.get("stage"),
                    "v1_cagr": wa.get("cagr"), "v2_cagr": wb.get("cagr"),
                    "v1_sharpe": wa.get("sharpe") if wa else (a.get("screen") or {}).get("sharpe"),
                    "v2_sharpe": wb.get("sharpe") if wb else (b.get("screen") or {}).get("sharpe"),
                    "v1_max_dd": wa.get("max_dd"), "v2_max_dd": wb.get("max_dd"),
                    "v2_turnover_annual": wb.get("turnover_annual"), "v2_cost_drag_annual": wb.get("cost_drag_annual"),
                    "v2_legacy_concat_sharpe": wb.get("legacy_concat_sharpe"),
                    "replication": b.get("replication"), "v2_reasons": "; ".join(b.get("reasons") or [])})
    return pd.DataFrame(out)


def _pct(x, d=1):
    return "–" if x is None or pd.isna(x) else f"{x:.{d}%}"


def _num(x, d=2):
    return "–" if x is None or pd.isna(x) else f"{x:.{d}f}"


def write(state: dict, hyps: list, summary: dict):
    lb = leaderboard()
    registry.RES.mkdir(exist_ok=True)
    if not lb.empty:
        lb.to_csv(registry.RES / "leaderboard.csv", index=False)
    cmp_ = engine_comparison()
    if not cmp_.empty:
        cmp_.to_csv(registry.RES / "engine_comparison.csv", index=False)
    stages = pd.Series(state["status"]).value_counts().to_dict()
    n_blocked = sum(1 for h in hyps if h.get("status") == "blocked_data")
    tested = len(state["status"])
    passed_screen = sum(v not in ("rejected_screen", "error") for v in state["status"].values())
    passed_oos = sum(v in ("validated_wf", "validated_holdout", "paper_trading", "rejected_holdout")
                     for v in state["status"].values())
    validated = lb[lb.stage.isin(["validated_wf", "validated_holdout", "paper_trading"]) & ~lb.biased.fillna(False).astype(bool)] if not lb.empty else lb
    best = validated.sort_values("oos_sharpe", ascending=False).head(1) if not validated.empty else None
    best_screen = lb.sort_values("oos_cagr", ascending=False).head(1) if not lb.empty else None

    L = [f"# APEX research report ({date.today()})",
         "", "_All figures are simulated research results, not trading results._", "",
         "## Executive summary", "",
         f"- Engine version: {__import__('apex.backtest', fromlist=['ENGINE_VERSION']).ENGINE_VERSION} "
         "(next-open fills, exact accounting, fail-closed validation, volatility-matched SPA; see docs/)",
         f"- Hypotheses registered: {len(hyps)} ({n_blocked} blocked by data); tested so far: {tested}",
         f"- Experiments (parameter trials) completed: {state['total_trials']} across {state['cycles']} cycles",
         f"- Rejected: {sum(v.startswith('rejected') for v in state['status'].values())} | passed initial screen: {passed_screen} "
         f"| passed out-of-sample validation: {passed_oos} | paper trading: {stages.get('paper_trading', 0)}",
         f"- Holdout openings (each counted against us): {len(state['holdout_openings'])}",
         f"- Current market regime ({summary['regime'].get('production')} model): {summary['regime'].get('current')}",
         ""]
    if best is not None and len(best):
        b = best.iloc[0]
        L.append(f"- **Best validated strategy:** {b.id} ({b.family}, {b.universe}): OOS {_pct(b.oos_cagr)} CAGR "
                 f"= {_pct(b.oos_monthly, 2)}/month, Sharpe {_num(b.oos_sharpe)}, max DD {_pct(b.oos_max_dd)}")
        gap = {k: (b.oos_monthly or 0) - v for k, v in TARGETS.items()}
        L.append("- **Gap vs research objectives (monthly):** " + ", ".join(f"{k}: {v:+.2%}" for k, v in gap.items()))
    else:
        L.append("- **Best validated strategy:** none has passed validation yet.")
        if best_screen is not None and len(best_screen) and pd.notna(best_screen.iloc[0].oos_cagr):
            b = best_screen.iloc[0]
            L.append(f"- Best unvalidated walk-forward result (NOT validated): {b.id} {_pct(b.oos_cagr)} CAGR "
                     f"({_pct(b.oos_monthly, 2)}/month), rejected because: {b.why}")
        L.append(f"- **Gap vs 4%/month benchmark:** no validated strategy, so the full 4.00%/month gap remains.")
    pv = summary["portfolio"].get("validated") or {}
    pe = summary["portfolio"].get("exploratory_all_wf_streams") or {}
    if pv:
        k, v = max(((k, v) for k, v in pv.items() if not k.startswith("_")), key=lambda kv: kv[1]["sharpe"])
        L.append(f"- **Best validated portfolio:** {k}: {_pct(v['cagr'])} CAGR ({_pct(v['monthly'], 2)}/month), "
                 f"Sharpe {_num(v['sharpe'])}, max DD {_pct(v['max_dd'])}, P(50% DD in 1y) {_pct(v['p_dd50_1y'])}")
    elif pe:
        k, v = max(((k, v) for k, v in pe.items() if not k.startswith("_")), key=lambda kv: kv[1]["sharpe"])
        L.append(f"- Exploratory portfolio of ALL walk-forward streams (includes rejected strategies, NOT validated): "
                 f"{k}: {_pct(v['cagr'])} CAGR, Sharpe {_num(v['sharpe'])}, max DD {_pct(v['max_dd'])}")
    L += ["", "## This cycle", ""] + [f"- {x}" for x in summary["ran"]] + [
        "", f"Next in queue: {', '.join(summary['next_queue'])}", ""]
    if summary["paper"]:
        L += ["## Paper trading (simulated forward test)", ""]
        for k, v in summary["paper"].items():
            L.append(f"- {k}: {v.get('status')} ({v.get('days')} days, fwd return {_pct(v.get('forward_return'))})")
        L.append("")
    if not lb.empty:
        cols = ["id", "family", "universe", "stage", "hist_sharpe", "oos_cagr", "oos_monthly", "oos_sharpe",
                "oos_max_dd", "dsr", "pbo", "holdout_sharpe", "n_trades", "why"]
        t = lb[cols].copy()
        for c in ("oos_cagr", "oos_monthly", "oos_max_dd"):
            t[c] = t[c].map(lambda x: _pct(x, 2 if c == "oos_monthly" else 1))
        for c in ("hist_sharpe", "oos_sharpe", "dsr", "pbo", "holdout_sharpe"):
            t[c] = t[c].map(_num)
        L += ["## Leaderboard (latest experiment per hypothesis)", "", t.to_markdown(index=False), ""]
    blocked = [h for h in hyps if h.get("status") == "blocked_data"]
    if blocked:
        L += ["## Research bottlenecks (blocked hypotheses)", ""]
        L += [f"- {h['id']} {h['family']}: {h.get('blocker')}" for h in blocked]
        L.append("")
    L += ["## Regime model (champion vs challenger)", "", "```", json.dumps(summary["regime"], indent=1, default=str), "```"]
    (registry.RES / "REPORT.md").write_text("\n".join(L))
