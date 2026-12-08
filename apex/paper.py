"""Paper trading (forward testing) and degradation detection.

Simulated only. Every row is labeled SIMULATED. For each strategy promoted to
paper trading, each run computes the strategy's target weights as of the latest
close and books yesterday's simulated position against today's close-to-close
return, net of the same cost model used in research.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import stats
from .backtest import CostModel
from .data import Panel
from .strategies import REGISTRY

PAPER = Path(__file__).resolve().parent.parent / "results" / "paper"


def update(name: str, hyp: dict, params: dict, panel: Panel, since: str) -> pd.Series:
    """Rebuild the forward record from `since` (promotion date). Deterministic, so
    re-running never double-books; positions are those the strategy would have held."""
    PAPER.mkdir(parents=True, exist_ok=True)
    uni = panel.subset(hyp["universe_symbols"]) if hyp.get("universe_symbols") else panel
    w = REGISTRY[hyp["strategy"]](uni, **params).reindex(uni.close.index).fillna(0)
    cost = CostModel.for_asset(hyp.get("asset_class", "etf"))
    held = w.shift(1).fillna(0)
    gross = (held * uni.returns.fillna(0)).sum(axis=1)
    c = cost.cost_rate((w - w.shift(1).fillna(0)).abs(), uni.dollar_volume).sum(axis=1).shift(1).fillna(0)
    fwd = (gross - c).loc[since:]
    rec = pd.DataFrame({"date": fwd.index.strftime("%Y-%m-%d"), "net_return": fwd.values,
                        "label": "SIMULATED"})
    rec.to_csv(PAPER / f"{name}.csv", index=False)
    latest = w.iloc[-1]
    (PAPER / f"{name}_positions.json").write_text(json.dumps(
        {"as_of": str(w.index[-1].date()), "label": "SIMULATED target weights",
         "weights": {k: round(float(v), 4) for k, v in latest.items() if abs(v) > 1e-6}}, indent=1))
    return fwd


def degradation(forward: pd.Series, wf: pd.Series, n_boot: int = 500) -> dict:
    """Is forward performance consistent with the walk-forward distribution?
    p_value = share of bootstrapped WF paths of equal length that did worse."""
    n = len(forward)
    if n < 20 or len(wf) < 250:
        return {"status": "insufficient_forward_data", "days": n}
    fwd_ret = float((1 + forward).prod() - 1)
    rng = np.random.default_rng(0)
    x = wf.dropna().values
    sims = []
    for _ in range(n_boot):
        idx = stats.stationary_bootstrap_idx(n, 20, rng)
        sims.append(np.prod(1 + x[idx % len(x)]) - 1)
    p = float(np.mean(np.array(sims) <= fwd_ret))
    status = "degraded" if p < 0.05 else ("watch" if p < 0.2 else "consistent")
    return {"status": status, "days": n, "forward_return": fwd_ret, "p_value": p,
            "expected_median": float(np.median(sims))}
