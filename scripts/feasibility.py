"""Small-account feasibility for representative strategies (research scenarios, SIMULATED).
Reads the latest experiment record per hypothesis and writes results/feasibility.csv.
Usage: python scripts/feasibility.py H018 GPT001 H114 GPT004b H001"""
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROFILES = [150, 500, 1_000, 5_000, 10_000, 25_000, 100_000]
MIN_ORDER = {"etf": 1.00, "stock": 1.00, "crypto": 1.00}   # $1 fractional minimum; crypto practical floor $1
POSITIONS = {"crypto_rm_momentum": 2, "tsmom": 10, "xs_momentum": 3, "trend_ma": 10, "inverse_vol": 3,
             "vol_managed": 1, "vol_target_market": 1, "breadth_overlay": 1, "dual_momentum": 1, "ensemble": 16,
             "low_vol": 3, "residual_momentum": 3, "downside_momentum": 3, "hysteresis_momentum": 3}


def latest(hid):
    rec = None
    for line in (ROOT / "results" / "experiments.jsonl").read_text().splitlines():
        r = json.loads(line)
        if r.get("hypothesis_id") == hid and r.get("stage") not in ("error", "requeued") and r.get("wf"):
            rec = r
    return rec


def main(ids):
    rows = []
    for hid in ids:
        r = latest(hid)
        if r is None:
            continue
        wf, o = r["wf"], r.get("overfit", {})
        ac = "crypto" if r["universe"].startswith("crypto") else "etf"
        npos = POSITIONS.get(r["strategy"], 3)
        turn = wf.get("turnover_annual") or 0.0
        drag = wf.get("cost_drag_annual") or 0.0
        stress_key = "observed_stress" if ac == "crypto" else "2x"
        st = (o.get("cost_stress") or {}).get(stress_key, {})
        for cap in PROFILES:
            per_pos = cap / npos
            # smallest rebalance trade ~ 1/20 of a position's value; below the minimum order it cannot be placed
            min_trade = per_pos / 20
            rows.append({
                "id": hid, "stage": r["stage"], "engine": r.get("engine_version"), "account": cap,
                "positions": npos, "per_position_$": round(per_pos, 2),
                "small_rebalances_blocked": min_trade < MIN_ORDER[ac],
                "sim_cagr": wf["cagr"], "sim_max_dd": wf["max_dd"],
                "sim_$_per_year": round(cap * wf["cagr"], 2), "worst_dd_$": round(cap * wf["max_dd"], 2),
                "annual_turnover_x": round(turn, 2), "cost_drag_%": round(100 * drag, 2),
                "cost_$_per_year": round(cap * drag, 2),
                f"stress_{stress_key}_cagr": st.get("cagr"),
                "label": "SIMULATED, NOT VALIDATED" if not r["stage"].startswith("validated") else "SIMULATED"})
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / "results" / "feasibility.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:] or ["GPT001", "H018", "H114", "GPT004b", "H111"])
