"""Synthetic calibration of the full validation pipeline (engine v2): false-positive rate on pure
random walks and detection power on a planted cross-sectional momentum edge. Writes
results/calibration_engine_v2.json. Usage: python scripts/calibration.py"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from apex.backtest import ENGINE_VERSION  # noqa: E402
from apex.data import synthetic_panel  # noqa: E402
from apex.validation import evaluate  # noqa: E402

FAMILIES = [("xs_momentum", {"lookback": [63, 126, 252], "top": [2, 3]}),
            ("tsmom", {"lookback": [63, 126, 252]}),
            ("rsi2", {"entry": [5, 10, 20]}),
            ("trend_ma", {"fast": [20, 50], "slow": [100, 200]}),
            ("low_vol", {"window": [63, 126], "top": [3]}),
            ("dual_momentum", {"lookback": [126, 252], "top": [2]})]


def hyp(s, p):
    return {"id": f"CAL-{s}", "family": "cal", "strategy": s, "params": p, "asset_class": "etf"}


def main():
    t0 = time.time()
    noise = []
    for seed in range(8):
        pan = synthetic_panel(n_assets=10, n_days=2520, seed=100 + seed, drift=0.0002)
        bench = pan.returns.mean(axis=1).fillna(0)
        for s, p in FAMILIES:
            ev = evaluate(hyp(s, p), pan, "2020-06-01", 50, None, benchmark=bench, open_holdout=True)
            noise.append({"seed": seed, "strategy": s, "stage": ev.stage})
    power = []
    for strength in (0.0, 0.2, 0.4, 0.6):
        for seed in range(4):
            pan = synthetic_panel(n_assets=12, n_days=2520, seed=7 + seed, edge={"kind": "momentum", "strength": strength})
            bench = pan.returns.mean(axis=1).fillna(0)
            ev = evaluate(hyp("xs_momentum", {"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [5]}),
                          pan, "2020-06-01", 10, None, benchmark=bench, open_holdout=True)
            power.append({"strength": strength, "seed": seed, "stage": ev.stage,
                          "wf_sharpe": ev.wf.get("sharpe")})
    val = lambda st: st.startswith("validated")  # noqa: E731
    out = {"engine_version": ENGINE_VERSION, "seconds": round(time.time() - t0),
           "noise_experiments": len(noise), "noise_validated": sum(val(x["stage"]) for x in noise),
           "noise_stage_counts": {k: sum(x["stage"] == k for x in noise) for k in {x["stage"] for x in noise}},
           "power_validated_by_strength": {str(s): f"{sum(val(x['stage']) for x in power if x['strength'] == s)}/4"
                                           for s in (0.0, 0.2, 0.4, 0.6)},
           "noise": noise, "power": power,
           "benchmark": "equal-weight synthetic universe (volatility-matched in SPA)"}
    Path(__file__).resolve().parent.parent.joinpath("results", "calibration_engine_v2.json").write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k not in ("noise", "power")})


if __name__ == "__main__":
    main()
