"""Engine v2 regression tests: exact portfolio accounting, execution timing, statistics (AUD-001..016).
Every test uses a deterministic hand-computable market."""
import math

import numpy as np
import pandas as pd
import pytest

from apex import backtest, stats
from apex.backtest import CostModel, run
from apex.data import Panel, synthetic_panel
from apex.validation import evaluate, walk_forward

FREE = CostModel(half_spread_bps=0, impact_coef=0, max_participation=1e9)


def mk(close: dict, open_: dict | None = None, freq="B", vol=1e12, start="2021-01-04"):
    n = len(next(iter(close.values())))
    idx = pd.date_range(start, periods=n, freq=freq)
    c = pd.DataFrame(close, index=idx, dtype=float)
    o = pd.DataFrame(open_ if open_ is not None else close, index=idx, dtype=float)
    v = pd.DataFrame(vol, index=idx, columns=c.columns, dtype=float)
    return Panel(c, o, c.copy(), c.copy(), v)


def const_w(pan, **w):
    return pd.DataFrame({k: float(v) for k, v in w.items()}, index=pan.close.index)


# ---------------------------------------------------------------- AUD-001 / AUD-002 timing
def test_next_open_fill_excludes_overnight_gap_after_signal():
    # signal at close of row 7 (100); next open gaps to 105; close 110
    pan = mk({"A": [100.0] * 8 + [110, 110]}, {"A": [100.0] * 8 + [105, 110]})
    w = pd.DataFrame({"A": [0.0] * 7 + [1, 1, 1]}, index=pan.close.index)
    r = run(pan, w, FREE).gross
    assert abs(r.loc[pan.close.index[8]] - (110 / 105 - 1)) < 1e-12   # only open->close of the fill day
    r_moc = run(pan, w, FREE, fill="close").gross                     # v1-equivalent MOC fill
    assert abs(r_moc.loc[pan.close.index[8]] - 0.10) < 1e-12


def test_large_gap_and_intraday_reversal_exact_compounding():
    # hold 100% A, then switch to 100% B at the next open. A gaps +20% overnight then reverses -25% intraday.
    pan = mk({"A": [100.0] * 7 + [100, 90, 90], "B": [100.0] * 10},
             {"A": [100.0] * 7 + [100, 120, 90], "B": [100.0] * 10})
    w = pd.DataFrame({"A": [1.0] * 7 + [0, 0, 0], "B": [0.0] * 7 + [1, 1, 1]}, index=pan.close.index)
    res = run(pan, w, FREE)
    day = pan.close.index[8]
    # A held overnight (+20%), sold at the 120 open, B held intraday (0%): exactly +20%
    assert abs(res.returns.loc[day] - 0.20) < 1e-12
    legacy = backtest.run(pan, w, FREE, fill="close").returns.loc[day]   # MOC switch: B all day
    assert abs(legacy) < 1e-12


# ---------------------------------------------------------------- AUD-003 drift / turnover
def test_two_asset_weight_drift_and_rebalance_turnover():
    a = [100.0] * 5 + [200.0] * 5
    pan = mk({"A": a, "B": [100.0] * 10})
    w = const_w(pan, A=0.5, B=0.5)
    res = run(pan, w, CostModel(half_spread_bps=10, impact_coef=0, max_participation=1e9))
    # bought once, never traded again: weights drift to 2/3, 1/3
    assert res.turnover.sum() == pytest.approx(1.0, abs=2e-3)   # one purchase (net of its cost)
    assert res.weights.iloc[-1]["A"] == pytest.approx(2 / 3, rel=1e-6)
    # with a 5% drift band the portfolio is rebalanced back to 50/50 and pays for it
    res2 = run(pan, w, CostModel(half_spread_bps=10, impact_coef=0, max_participation=1e9), drift_band=0.05)
    assert res2.turnover.sum() > res.turnover.sum() + 0.3
    assert res2.weights.iloc[-1]["A"] == pytest.approx(0.5, abs=1e-3)


def test_buy_and_hold_equals_asset_return():
    px = np.linspace(100, 150, 30)
    pan = mk({"A": px})
    res = run(pan, const_w(pan, A=1.0), FREE)
    assert (1 + res.returns).prod() == pytest.approx(px[-1] / px[1], rel=1e-9)  # bought at the open of row 1


# ---------------------------------------------------------------- costs, prices
def test_flat_prices_lose_exactly_the_costs():
    pan = mk({"A": [100.0] * 20})
    flip = pd.DataFrame({"A": [1.0, 0.0] * 10}, index=pan.close.index)
    res = run(pan, flip, CostModel(half_spread_bps=10, impact_coef=0, max_participation=1e9))
    n_trades = int((res.turnover > 0).sum())
    assert (1 + res.returns).prod() == pytest.approx((1 - 0.001) ** n_trades, rel=1e-4)
    assert res.weights.abs().sum(axis=1).max() <= 1.0 + 1e-12      # costs never create leverage
    assert res.gross.abs().sum() == 0


@pytest.mark.parametrize("direction", [1, -1])
def test_monotonic_markets(direction):
    px = 100 * (1 + direction * 0.01) ** np.arange(40)
    pan = mk({"A": px})
    res = run(pan, const_w(pan, A=1.0), FREE)
    assert np.sign(res.returns.iloc[1:]).eq(direction).all()


def test_extreme_spread_destroys_turnover_strategy():
    rng = np.random.default_rng(0)
    pan = mk({"A": 100 * np.exp(np.cumsum(rng.normal(0, 0.01, 300)))})
    flip = pd.DataFrame({"A": np.tile([1.0, 0.0], 150)}, index=pan.close.index)
    r = run(pan, flip, CostModel(half_spread_bps=500, impact_coef=0, max_participation=1e9)).returns
    assert (1 + r).prod() < 0.01


# ---------------------------------------------------------------- AUD-015 missing data / liquidity
def test_missing_prices_cannot_be_traded_and_are_not_zero_returns():
    c = [100.0] * 6 + [np.nan, np.nan, 120.0, 120.0]
    pan = mk({"A": c, "B": [100.0] * 10})
    w = pd.DataFrame({"A": [0.0] * 5 + [1, 1, 1, 1, 1], "B": [1.0] * 5 + [0, 0, 0, 0, 0]}, index=pan.close.index)
    res = run(pan, w, FREE)
    # switch decided at row 5: B is sold at the row-6 open, but A has no price on rows 6-7, so the
    # portfolio sits in cash until A can first be bought at the row-8 open
    assert res.weights.loc[pan.close.index[6]].abs().sum() == 0
    assert res.weights.loc[pan.close.index[8], "A"] == pytest.approx(1.0)
    assert res.meta["blocked_trades"] >= 1
    assert res.returns.loc[pan.close.index[6]:pan.close.index[7]].abs().sum() == 0   # cash, not a fake 0% asset


def test_asset_inception_midway_cannot_be_bought_before_listing():
    pan = mk({"A": [np.nan] * 5 + [100.0] * 5, "B": [100.0] * 10})
    w = const_w(pan, A=0.5, B=0.5)
    res = run(pan, w, FREE)
    assert (res.weights.loc[: pan.close.index[5], "A"] == 0).all()
    assert res.weights.iloc[-1]["A"] > 0


def test_zero_liquidity_blocks_entries_and_partial_fills_complete_later():
    pan = mk({"A": [100.0] * 30}, vol=1.0)          # $100/day dollar volume
    res = run(pan, const_w(pan, A=1.0), CostModel(half_spread_bps=0, impact_coef=0, max_participation=0.01,
                                                     capital=10_000))
    assert res.weights["A"].max() < 0.01             # 1% of $100/day on a $10k account: $1/day, never builds a position
    pan2 = mk({"A": [100.0] * 30}, vol=60.0)         # $6,000/day -> $60/day tradable
    res2 = run(pan2, const_w(pan2, A=1.0), CostModel(half_spread_bps=0, impact_coef=0, max_participation=0.01,
                                                       capital=600))
    held = res2.weights["A"]
    assert held.iloc[2] < 1 and held.iloc[-1] == pytest.approx(1.0)   # partial fills, then complete
    assert res2.meta["partial_fill_days"] > 0


def test_no_leverage_and_forced_liquidation():
    pan = mk({"A": [100.0] * 5 + [0.5] + [0.5] * 4})
    w = const_w(pan, A=3.0)
    res = run(pan, w, FREE)                         # gross capped at 1.0 -> no leverage
    assert res.weights.abs().sum(axis=1).max() <= 1.0 + 1e-9
    lev = run(pan, w, FREE, max_gross=3.0)          # 3x into a -99.5% day: equity wiped, not negative
    assert lev.returns.min() == -1.0
    assert (1 + lev.returns).prod() == 0.0


def test_crypto_weekend_calendar_and_annualization():
    pan = mk({"BTC-USD": 100 * 1.001 ** np.arange(60)}, freq="D")
    res = run(pan, const_w(pan, **{"BTC-USD": 1.0}), CostModel.for_asset("crypto"))
    assert res.meta["periods_per_year"] == 365
    assert res.returns.index.dayofweek.max() == 6                  # trades and accrues on weekends
    assert CostModel.for_asset("crypto").half_spread_bps == 50      # engine v2 base case
    assert CostModel.for_asset("crypto", scenario="observed_stress").half_spread_bps == 95


def test_net_closed_trades_include_costs_and_exclude_open_positions():
    pan = mk({"A": [100.0] * 4 + [110.0] * 6})
    w = pd.DataFrame({"A": [0, 1, 1, 1, 1, 0, 0, 0, 1, 1]}, index=pan.close.index, dtype=float)
    res = run(pan, w, CostModel(half_spread_bps=50, impact_coef=0, max_participation=1e9))
    assert len(res.trades) == 1 and res.meta["open_trades_at_end"] == 1
    assert res.trades.iloc[0] == pytest.approx(0.10 - 0.005 - 0.005 * 1.1, abs=2e-3)   # net of entry+exit


# ---------------------------------------------------------------- AUD-004 walk-forward transitions
def test_walk_forward_charges_parameter_switch_costs():
    pan = synthetic_panel(n_assets=6, n_days=2520, seed=11)
    cost = CostModel(half_spread_bps=30, impact_coef=0, max_participation=1e9)
    oos, chosen, R = walk_forward(pan, "xs_momentum", {"lookback": [21, 126], "skip": [0], "top": [2], "rebalance": [21]},
                                  cost, train_years=3)
    legacy = oos.attrs["legacy_concat"]
    switches = sum(1 for a, b in zip(chosen, chosen[1:]) if a["lookback"] != b["lookback"])
    assert len(oos) == len(legacy)
    if switches:
        assert (1 + oos).prod() != pytest.approx((1 + legacy).prod(), rel=1e-12)
    assert oos.attrs["turnover_annual"] > 0


# ---------------------------------------------------------------- statistics (AUD-006/007/008)
def test_first_period_loss_counts_in_drawdown():
    r = pd.Series([-0.10, 0.01, 0.01], index=pd.bdate_range("2021", periods=3))
    assert stats.metrics(r)["max_dd"] == pytest.approx(-0.10)
    assert stats.drawdown_stats(r)["max_dd_duration"] == 3


@pytest.mark.parametrize("h", [50, 100, 300])
def test_bootstrap_horizons(h):
    r = pd.Series(np.random.default_rng(0).normal(0.001, 0.01, 100))
    b = stats.bootstrap(r, n_boot=50, horizon=h)
    assert b["status"] == "ok" and b["horizon"] == h


def test_bootstrap_edge_cases():
    assert stats.bootstrap(pd.Series([], dtype=float))["status"] == "insufficient_data"
    assert stats.bootstrap(pd.Series([0.01]))["status"] == "insufficient_data"
    c = stats.bootstrap(pd.Series([0.001] * 50), n_boot=20)
    assert c["cagr_p05"] == pytest.approx(c["cagr_p95"]) and c["p_loss"] == 0
    idx = stats.stationary_bootstrap_idx(7, 3, np.random.default_rng(0), out_len=1000)
    assert idx.min() >= 0 and idx.max() < 7


def test_risk_of_ruin_thresholds_and_capital_impairment():
    r = pd.Series(np.random.default_rng(1).normal(0.0, 0.03, 500))
    a = stats.risk_of_ruin(r, threshold=0.3, n_boot=300)
    b = stats.risk_of_ruin(r, threshold=0.5, n_boot=300)
    assert a["p_drawdown_breach"] >= b["p_drawdown_breach"]
    assert a["p_capital_impairment"] <= a["p_drawdown_breach"]   # impairment from start <= peak-to-trough
    wipe = stats.risk_of_ruin(pd.Series([-0.6, 0.1] * 50), leverage=2.0, n_boot=50)
    assert wipe["p_wipeout"] == 1.0


def test_constant_returns_inference_is_defined():
    r = pd.Series([0.001] * 300)
    m = stats.metrics(r)
    assert m["sharpe"] == 0.0 and m["max_dd"] == 0.0
    assert math.isfinite(stats.psr(r))


# ---------------------------------------------------------------- AUD-011 fail closed / AUD-012 risk
def test_missing_benchmark_fails_closed_and_small_grid_pbo_not_applicable():
    pan = synthetic_panel(n_assets=12, n_days=2520, seed=7, edge={"kind": "momentum", "strength": 0.6})
    h = {"id": "T", "family": "t", "strategy": "xs_momentum", "asset_class": "etf",
         "params": {"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [5]}}
    ev = evaluate(h, pan, "2020-06-01", 10, None, benchmark=None)
    assert ev.stage == "rejected_validation" and any("fail closed" in x for x in ev.reasons)
    assert ev.overfit["tests"]["pbo"]["status"] == "not_applicable"


def test_vol_matched_spa_does_not_reward_leverage_or_punish_derisking():
    rng = np.random.default_rng(3)
    b = pd.Series(rng.normal(0.0004, 0.01, 2000))
    half = 0.5 * b
    lev = 1.5 * b
    from apex.validation import _vol_matched_excess
    p_half = stats.spa_test(_vol_matched_excess(half, b).to_frame("s"), n_boot=300)["spa_p"]
    p_lev = stats.spa_test(_vol_matched_excess(lev, b).to_frame("s"), n_boot=300)["spa_p"]
    assert p_half > 0.1 and p_lev > 0.1      # scaled copies of the benchmark are not alpha either way


def test_risk_class_gate():
    from apex.validation import risk_class
    assert [risk_class(x) for x in (-0.1, -0.3, -0.45, -0.87)] == ["A", "B", "C", "D"]


def test_walk_forward_excludes_pre_activity_warmup():
    """2.0.1 fix: bars before any configuration holds a position are neither training nor OOS data."""
    pan = synthetic_panel(n_assets=6, n_days=3000, seed=12)
    pan.close.iloc[:1500, :] = np.nan            # assets list only half-way through the sample
    cost = CostModel(half_spread_bps=1, impact_coef=0, max_participation=1e9)
    oos, chosen, R = walk_forward(pan, "xs_momentum", {"lookback": [63, 126], "skip": [0], "top": [2], "rebalance": [21]},
                                  cost, train_years=2)
    first_trade = pan.close.index[1500]
    assert R.index[0] >= first_trade
    assert oos.index[0] >= first_trade + pd.DateOffset(years=2)


def test_pbo_handles_configs_that_never_trade():
    M = pd.DataFrame(np.zeros((400, 5)))
    M.iloc[300:, :] = np.random.default_rng(0).normal(0, 0.01, (100, 5))
    out = stats.pbo_cscv(M)
    assert out["n_combos"] >= 0


def test_trade_return_uses_committed_capital_and_splits_flips():
    """Red team F5: scaling in through partial fills must not inflate trade returns; F4: a long->short
    flip attributes the flip bar's pre-fill P&L to the old trade only."""
    pan = mk({"A": [100.0] * 25 + [110.0] * 25}, vol=60.0)       # $6,000/day -> 1% = $60/day tradable
    w = pd.DataFrame({"A": [1.0] * 27 + [0.0] * 23}, index=pan.close.index)
    res = run(pan, w, CostModel(half_spread_bps=0, impact_coef=0, max_participation=0.01, capital=600))
    assert (1 + res.returns).prod() - 1 == pytest.approx(0.10, abs=1e-9)
    assert len(res.trades) == 1 and res.trades.iloc[0] == pytest.approx(0.10, abs=1e-6)   # v2.0: +100%
    pan2 = mk({"A": [100.0] * 4 + [110.0] * 2 + [99.0] * 4})
    w2 = pd.DataFrame({"A": [1, 1, 1, 1, 1, -1, -1, -1, -1, 0]}, index=pan2.close.index, dtype=float)
    r2 = run(pan2, w2, FREE)
    assert list(r2.trades.round(6)) == [-0.01] and r2.meta["open_trades_at_end"] == 1


def _edge_panel():
    return synthetic_panel(n_assets=12, n_days=2520, seed=7, edge={"kind": "momentum", "strength": 0.6})


def _mom_hyp(**kw):
    return {"id": "T", "family": "t", "strategy": "xs_momentum", "asset_class": "etf",
            "params": {"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [5]}, **kw}


def test_engine_210_gates_recorded_and_holdout_never_reopened():
    pan = _edge_panel()
    bench = pan.returns.mean(axis=1).fillna(0)
    ev = evaluate(_mom_hyp(), pan, "2020-06-01", 10, None, benchmark=bench, open_holdout=True,
                  previous_holdout_openings=1)
    t = ev.overfit["tests"]
    assert {"cost_stress", "fill_delay", "spa_default"} <= set(t)
    assert all(t[k]["status"] in ("pass", "fail") for k in ("cost_stress", "fill_delay", "spa_default"))
    if ev.stage == "validated_wf":
        assert ev.holdout.get("status") == "previously_opened"     # not reopened


def test_cost_stress_gate_rejects_cost_fragile_strategy():
    pan = _edge_panel()
    bench = pan.returns.mean(axis=1).fillna(0)
    fragile = _mom_hyp(params={"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [1]})
    from apex import validation
    old = validation.CostModel.for_asset

    def pricey(kind, capital=10_000, scenario=None):       # ETF 2x scenario made very expensive
        c = old(kind, capital, scenario)
        if scenario == "2x":
            c.half_spread_bps = 200
        return c
    validation.CostModel.for_asset = pricey
    try:
        ev = evaluate(fragile, pan, "2020-06-01", 10, None, benchmark=bench)
    finally:
        validation.CostModel.for_asset = old
    assert ev.overfit["tests"]["cost_stress"]["status"] == "fail" and ev.stage == "rejected_validation"


def test_market_on_close_is_exploratory_unless_pre_close():
    pan = mk({"A": list(100 * 1.001 ** np.arange(30))})
    r = run(pan, const_w(pan, A=1.0), FREE, fill="close")
    assert r.meta["execution_class"] == "exploratory_market_on_close"
