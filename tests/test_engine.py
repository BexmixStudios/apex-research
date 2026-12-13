"""Engine tests. The key ones check the research process on synthetic markets
where the truth is known: no false discoveries on pure noise, detection of a
planted edge, and no strategy able to see the future."""
import math

import numpy as np
import pandas as pd
import pytest

from apex import backtest, stats
from apex.data import Panel, synthetic_panel, validate
from apex.strategies import REGISTRY
from apex.validation import evaluate

FAST_PARAMS = {"ml_classifier": {"min_train": 300, "refit": 126}, "pairs": {"window": 60}}


# ---------------------------------------------------------------- causality
def _scramble_after(panel: Panel, k: int, seed=9) -> Panel:
    rng = np.random.default_rng(seed)
    p = {}
    for name in ("close", "open", "high", "low", "volume"):
        df = getattr(panel, name).copy()
        df.iloc[k:] = df.iloc[k:].values * rng.uniform(0.5, 1.5, df.iloc[k:].shape)
        p[name] = df
    return Panel(**p, meta=panel.meta)


@pytest.mark.parametrize("name", [n for n in REGISTRY if n != "ensemble"] + ["ensemble"])
def test_no_lookahead(name):
    """Changing prices after day k must not change any weight on or before day k-1."""
    pan = synthetic_panel(n_assets=6, n_days=900, seed=3)
    pan.close.columns = pan.open.columns = pan.high.columns = pan.low.columns = pan.volume.columns = \
        ["SPY", "A", "B", "C", "D", "E"]
    kw = FAST_PARAMS.get(name, {})
    if name in ("vol_target_market",):
        kw = {"asset": "SPY"}
    k = 700
    w1 = REGISTRY[name](pan, **kw)
    w2 = REGISTRY[name](_scramble_after(pan, k), **kw)
    a, b = w1.iloc[:k].fillna(0).values, w2.iloc[:k].fillna(0).values
    assert np.allclose(a, b, atol=1e-10), f"{name} uses future data"


def test_backtester_shifts_weights():
    """A 'strategy' that holds today's winners must not earn today's return."""
    pan = synthetic_panel(n_days=1500, seed=1)
    w = (pan.returns > 0).astype(float) / pan.close.shape[1]
    r = backtest.run(pan, w, backtest.CostModel(half_spread_bps=0, impact_coef=0))
    assert abs(stats.metrics(r.returns)["sharpe"]) < 1.0
    cheat = (pan.returns.shift(-1) > 0).astype(float) / pan.close.shape[1]  # explicit peek
    r2 = backtest.run(pan, cheat, backtest.CostModel(half_spread_bps=0, impact_coef=0))
    assert stats.metrics(r2.returns)["sharpe"] > 5  # sanity: peeking is detectable as absurd


# -------------------------------------------------------------- costs
def test_costs_reduce_returns_and_liquidity_caps():
    pan = synthetic_panel(n_days=600, seed=2)
    w = REGISTRY["rsi2"](pan)
    lo = backtest.run(pan, w, backtest.CostModel(half_spread_bps=0, impact_coef=0)).returns.sum()
    hi = backtest.run(pan, w, backtest.CostModel(half_spread_bps=30, impact_coef=20)).returns.sum()
    assert hi < lo
    tiny = Panel(pan.close, pan.open, pan.high, pan.low, pan.volume * 1e-6, pan.meta)
    res = backtest.run(tiny, pd.DataFrame(1 / 12, index=pan.close.index, columns=pan.close.columns),
                       backtest.CostModel(capital=1e6))
    assert res.weights.abs().sum(axis=1).max() < 0.05  # cannot hold more than the market can absorb


# -------------------------------------------------------------- statistics
def test_psr_and_dsr():
    rng = np.random.default_rng(0)
    good = pd.Series(rng.normal(0.001, 0.01, 2520))
    noise = pd.Series(rng.normal(0.0, 0.01, 2520))
    assert stats.psr(good) > 0.99 and stats.psr(noise) < 0.95
    assert stats.dsr(good, 1) > stats.dsr(good, 1000)  # more trials -> less confidence


def test_pbo_detects_overfitting():
    # on pure noise the best in-sample config is a coin flip out of sample: PBO ~ 0.5 on average
    vals = [stats.pbo_cscv(pd.DataFrame(np.random.default_rng(s).normal(0, 0.01, (2000, 30))))["pbo"]
            for s in range(8)]
    assert 0.35 < np.mean(vals) < 0.65
    noise = pd.DataFrame(np.random.default_rng(1).normal(0, 0.01, (2000, 30)))
    real = noise.copy()
    real[0] += 0.002
    assert stats.pbo_cscv(real)["pbo"] < 0.1


def test_spa_reality_check():
    rng = np.random.default_rng(2)
    noise = pd.DataFrame(rng.normal(0, 0.01, (1500, 20)))
    assert stats.spa_test(noise, n_boot=300)["spa_p"] > 0.05
    real = noise.copy()
    real[3] += 0.0015
    assert stats.spa_test(real, n_boot=300)["spa_p"] < 0.05


def test_bootstrap_and_metrics():
    rng = np.random.default_rng(3)
    r = pd.Series(rng.normal(0.0005, 0.01, 1500), index=pd.bdate_range("2015", periods=1500))
    m = stats.metrics(r)
    assert -1 < m["max_dd"] < 0 and m["n_obs"] == 1500
    assert abs(m["monthly"] - ((1 + m["cagr"]) ** (1 / 12) - 1)) < 1e-12
    b = stats.bootstrap(r, n_boot=200)
    assert b["cagr_p05"] < b["cagr_p50"] < b["cagr_p95"]
    assert 0 <= b["p_drawdown_50"] <= 1


# -------------------------------------------------------- data validation
def test_data_validation_repairs():
    idx = pd.bdate_range("2020", periods=300)
    df = pd.DataFrame({"open": 10.0, "high": 9.0, "low": 9.5, "close": 10.0, "adj_close": 10.0,
                       "volume": 1e6}, index=idx)
    df.iloc[5, df.columns.get_loc("close")] = -1
    df = pd.concat([df, df.iloc[[10]]])
    out, rep = validate(df, "X")
    assert not out.index.has_duplicates and (out.close > 0).all()
    assert (out.high >= out[["open", "close"]].max(axis=1)).all()
    assert any("stale" in i for i in rep.issues)


# ------------------------------------------- research process on known truths
def _ew(pan):
    """Equal-weight buy-and-hold of the synthetic universe: the benchmark for synthetic tests."""
    return pan.returns.mean(axis=1).fillna(0)


def _hyp(strategy, params, **kw):
    return {"id": f"T-{strategy}", "family": "test", "strategy": strategy, "params": params,
            "asset_class": "etf", **kw}


def test_no_false_discoveries_on_noise():
    """On random-walk markets the full pipeline should validate nothing."""
    validated = []
    for seed in range(3):
        pan = synthetic_panel(n_assets=10, n_days=2520, seed=100 + seed, drift=0.0002)
        for strat, params in [("xs_momentum", {"lookback": [63, 126, 252], "top": [2, 3]}),
                              ("tsmom", {"lookback": [63, 126, 252]}),
                              ("rsi2", {"entry": [5, 10, 20]}), ("trend_ma", {"fast": [20, 50], "slow": [100, 200]})]:
            ev = evaluate(_hyp(strat, params), pan, "2020-06-01", n_trials_global=50, trial_sr_var=None,
                          benchmark=_ew(pan))
            if ev.stage.startswith("validated"):
                validated.append((seed, strat))
    assert len(validated) <= 1, f"false discoveries: {validated}"


def test_detects_planted_momentum_edge():
    pan = synthetic_panel(n_assets=12, n_days=2520, seed=7, edge={"kind": "momentum", "strength": 0.6})
    ev = evaluate(_hyp("xs_momentum", {"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [5]}),
                  pan, "2020-06-01", n_trials_global=10, trial_sr_var=None, open_holdout=True, benchmark=_ew(pan))
    assert ev.stage in ("validated_wf", "validated_holdout"), (ev.stage, ev.reasons, ev.wf.get("sharpe"))


def test_load_panel_mixed_calendars(tmp_path):
    """ETFs (weekdays) and crypto (7 days) load into one panel; subsets drop non-trading days."""
    (tmp_path / "raw").mkdir()
    for sym, freq in (("SPY", "B"), ("BTC-USD", "D")):
        idx = pd.date_range("2020-01-01", periods=400, freq=freq)
        px = 100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.01, len(idx))))
        df = pd.DataFrame({"open": px, "high": px * 1.01, "low": px * 0.99, "close": px,
                           "adj_close": px * 0.98, "volume": 1e6}, index=idx)
        validate(df, sym)[0].to_parquet(tmp_path / "raw" / f"{sym}.parquet")
    from apex.data import load_panel
    p = load_panel(data_dir=tmp_path)
    assert set(p.close.columns) == {"SPY", "BTC-USD"}
    spy = p.subset(["SPY"])
    assert spy.close.index.dayofweek.max() <= 4 and spy.close.notna().all().all()
    assert np.allclose(spy.open["SPY"] / spy.close["SPY"], 1.0)  # OHLC rescaled by adj factor


def test_survivorship_biased_universe_cannot_be_promoted():
    pan = synthetic_panel(n_assets=12, n_days=2520, seed=7, edge={"kind": "momentum", "strength": 0.6})
    ev = evaluate(_hyp("xs_momentum", {"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [5]},
                       survivorship_biased=True), pan, "2020-06-01", 10, None, open_holdout=True,
                  benchmark=_ew(pan))
    assert ev.stage == "validated_wf_biased" and not ev.holdout


def test_holdout_must_not_trail_benchmark():
    pan = synthetic_panel(n_assets=12, n_days=2520, seed=7, edge={"kind": "momentum", "strength": 0.6})
    hold = pan.returns.index >= "2020-06-01"
    noise = np.random.default_rng(0).normal(0, 0.01, len(hold))
    bench = pd.Series(np.where(hold, 0.01 + noise, 0.0), index=pan.returns.index)  # stellar benchmark in holdout only
    ev = evaluate(_hyp("xs_momentum", {"lookback": [21, 63], "skip": [0], "top": [3], "rebalance": [5]}),
                  pan, "2020-06-01", 10, None, benchmark=bench, open_holdout=True)
    assert ev.stage in ("rejected_holdout", "rejected_validation"), ev.stage


def test_intraday_causality_gap_strategies():
    """open_to_close strategies may see the open of day t, never its close/high/low/volume."""
    pan = synthetic_panel(n_assets=8, n_days=900, seed=4)
    k = 700
    rng = np.random.default_rng(1)
    p2 = {}
    for name in ("close", "high", "low", "volume"):
        df = getattr(pan, name).copy()
        df.iloc[k:] = df.iloc[k:].values * rng.uniform(0.5, 1.5, df.iloc[k:].shape)
        p2[name] = df
    o = pan.open.copy()
    o.iloc[k + 1:] = o.iloc[k + 1:].values * rng.uniform(0.5, 1.5, o.iloc[k + 1:].shape)
    p2["open"] = o
    scrambled = Panel(**p2, meta=pan.meta)
    for name, kw in (("gap_fade", {"direction": "reversal"}), ("gap_fade", {"direction": "continuation"})):
        a = REGISTRY[name](pan, **kw).iloc[:k + 1].fillna(0).values
        b = REGISTRY[name](scrambled, **kw).iloc[:k + 1].fillna(0).values
        assert np.allclose(a, b), f"{name} {kw} uses same-day information beyond the open"


def test_session_decomposition():
    """Buy-and-hold: overnight + intraday returns compound to close-to-close (no costs)."""
    pan = synthetic_panel(n_assets=4, n_days=500, seed=5)
    w = pd.DataFrame(0.25, index=pan.close.index, columns=pan.close.columns)
    free = backtest.CostModel(half_spread_bps=0, impact_coef=0, max_participation=1e9)
    cc = backtest.run(pan, w, free).returns
    oc = backtest.run(pan, w, free, session="open_to_close").returns
    co = backtest.run(pan, w, free, session="close_to_open").returns
    idx = cc.index.intersection(oc.index).intersection(co.index)[5:]
    per_asset = (pan.close / pan.close.shift(1)).loc[idx]
    approx = (co.loc[idx] + oc.loc[idx])
    assert np.corrcoef(approx, cc.loc[idx])[0, 1] > 0.99
    # intraday round trips pay costs twice per day
    costly = backtest.run(pan, w, backtest.CostModel(half_spread_bps=5, impact_coef=0, max_participation=1e9),
                          session="open_to_close").returns
    assert abs((oc - costly).loc[idx].mean() - 2 * 5e-4) < 1e-6


def test_funding_strategies_causal_and_active():
    pan = synthetic_panel(n_assets=2, n_days=900, seed=6)
    for n in ("close", "open", "high", "low", "volume"):
        getattr(pan, n).columns = ["BTC-USD", "ETH-USD"]
    rng = np.random.default_rng(2)
    fund = {c: pd.Series(rng.normal(0.0003, 0.0004, 900), index=pan.close.index) for c in ("BTC-USD", "ETH-USD")}
    pan.meta["funding"] = fund
    k = 700
    fut = {c: s.copy() for c, s in fund.items()}
    for s in fut.values():
        s.iloc[k:] = rng.normal(0.01, 0.01, 900 - k)
    pan2 = Panel(pan.close, pan.open, pan.high, pan.low, pan.volume, dict(pan.meta, funding=fut))
    for name, kw in (("funding_filter", {}), ("funding_contrarian", {"z_entry": -1.0})):
        w1, w2 = REGISTRY[name](pan, **kw), REGISTRY[name](pan2, **kw)
        assert np.allclose(w1.iloc[:k].values, w2.iloc[:k].values), name
        assert w1.abs().sum().sum() > 0, f"{name} never trades"


def test_turn_of_month_calendar():
    """AUD-016: holds the last NYSE session and the first 3 NYSE sessions of each month, using the exchange
    calendar (holidays skipped), with next-session attribution."""
    from apex.calendar import next_session, sessions
    idx = sessions("2019-12-02", "2020-12-31")
    rng = np.random.default_rng(0)
    c = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.01, (len(idx), 2)), axis=0)), idx, ["SPY", "TLT"])
    pan = Panel(c, c, c, c, c * 0 + 1e6)
    w = REGISTRY["turn_of_month"](pan, before=1, after=3, assets="SPY")
    earned = set(next_session(w.index[w["SPY"] > 0]))
    s = pd.Series(idx, index=idx)
    want = set()
    for _, d in s.groupby(idx.to_period("M")):
        want |= set(d.iloc[:3]) | set(d.iloc[-1:])
    want = {d for d in want if d > idx[0]}
    assert earned - {next_session(pd.DatetimeIndex([idx[-1]]))[0]} == want
    # January 2020: Jan 1 is a holiday, so the first three sessions are Jan 2, 3 and 6
    assert {pd.Timestamp("2020-01-02"), pd.Timestamp("2020-01-03"), pd.Timestamp("2020-01-06")} <= earned
    assert pd.Timestamp("2020-01-07") not in earned
    assert (w["TLT"] == 0).all()
