"""Reproductions of audit findings against the ENGINE V1 functions, kept as documentation.
Each test asserts the v1 defect exists in the preserved legacy function (apex/legacy_v1.py)."""
import numpy as np
import pandas as pd

from apex import legacy_v1 as v1
from apex.data import Panel


def _panel(close, open_=None):
    idx = pd.bdate_range("2021-01-04", periods=len(next(iter(close.values()))))
    c = pd.DataFrame(close, index=idx)
    o = pd.DataFrame(open_ if open_ is not None else close, index=idx)
    v = pd.DataFrame(1e12, index=idx, columns=c.columns)
    return Panel(c, o, c.copy(), c.copy(), v)


def test_aud006_v1_drawdown_misses_first_period_loss():
    r = pd.Series([-0.10, 0.01, 0.01], index=pd.bdate_range("2021", periods=3))
    assert v1.metrics(r)["max_dd"] > -0.05  # true drawdown from initial capital is -10%


def test_aud007_v1_bootstrap_index_out_of_range():
    r = pd.Series(np.random.default_rng(0).normal(0, 0.01, 100))
    try:
        v1.bootstrap(r, n_boot=5, horizon=300)
        raised = False
    except IndexError:
        raised = True
    assert raised


def test_aud003_v1_turnover_ignores_drift():
    # 50/50 held constant: asset A doubles. A real portfolio drifts to 67/33; v1 charges zero turnover
    # while implicitly rebalancing back to 50/50 every day.
    pan = _panel({"A": np.linspace(100, 200, 50), "B": np.full(50, 100.0)})
    w = pd.DataFrame(0.5, index=pan.close.index, columns=["A", "B"])
    res = v1.run(pan, w, v1.CostModel(half_spread_bps=10, impact_coef=0, max_participation=1e9))
    assert res.turnover.iloc[1:].sum() == 0


def test_aud001_v1_fills_at_signal_close():
    # Signal at close t, earns close(t)->close(t+1): only achievable with a same-close fill.
    pan = _panel({"A": [100.0] * 8 + [110, 110]}, {"A": [100.0] * 8 + [105, 110]})
    w = pd.DataFrame({"A": [0.0] * 7 + [1, 1, 1]}, index=pan.close.index)
    res = v1.run(pan, w, v1.CostModel(half_spread_bps=0, impact_coef=0, max_participation=1e9))
    # decided at the close of row 7, it already earns the close(7)->close(8) move of +10%;
    # an order sent after that close can first fill at the open of row 8 (105): +4.76%
    assert abs(res.gross.loc[pan.close.index[8]] - 0.10) < 1e-12
