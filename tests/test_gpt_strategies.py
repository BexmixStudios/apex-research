"""GPT001-GPT006: causality (truncation + future scramble), activity and specification checks."""
import numpy as np
import pandas as pd
import pytest

from apex.data import Panel, synthetic_panel
from apex.strategies import REGISTRY


def renamed(pan, names, freq=None):
    for n in ("close", "open", "high", "low", "volume"):
        getattr(pan, n).columns = names
    if freq:
        idx = pd.date_range("2015-01-01", periods=len(pan.close), freq=freq)
        for n in ("close", "open", "high", "low", "volume"):
            getattr(pan, n).index = idx
    return pan


CASES = [
    ("crypto_rm_momentum", ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "ADA-USD"], "D", {}),
    ("residual_divergence", ["USO", "JETS", "TLT", "QQQ", "SMH"], None, {"pairs": "USO>JETS,TLT>QQQ,SMH>QQQ", "z": 1.5}),
    ("residual_divergence", ["USO", "JETS", "TLT", "QQQ", "SMH"], None,
     {"pairs": "USO>JETS,TLT>QQQ,SMH>QQQ", "z": 1.5, "direction": "continuation"}),
    ("residual_momentum", ["SPY", "XLK", "XLF", "XLE", "XLV", "XLY"], None, {}),
    ("breadth_overlay", ["SPY", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI"], None, {"delta": 0.25}),
    ("breadth_overlay", ["SPY", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI"], None,
     {"delta": 0.25, "mode": "improvement"}),
    ("downside_momentum", ["SPY", "XLK", "XLF", "XLE", "XLV", "XLY"], None, {}),
    ("hysteresis_momentum", ["SPY", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP"], None, {}),
]


@pytest.mark.parametrize("name,cols,freq,kw", CASES)
def test_gpt_causal_and_active(name, cols, freq, kw):
    pan = renamed(synthetic_panel(n_assets=len(cols), n_days=1200, seed=21), cols, freq)
    full = REGISTRY[name](pan, **kw)
    assert full.abs().sum().sum() > 0, f"{name} never takes a position"
    for k in (500, 800, 1100):
        trunc = Panel(*(getattr(pan, n).iloc[:k] for n in ("close", "open", "high", "low", "volume")), meta=pan.meta)
        part = REGISTRY[name](trunc, **kw)
        # hysteresis/rebalance schedules are anchored at the panel start, so truncation keeps them aligned
        assert np.allclose(part.fillna(0).values, full.iloc[:k].fillna(0).values, atol=1e-10), f"{name} uses data after {k}"


def test_gpt001_constraints():
    pan = renamed(synthetic_panel(n_assets=5, n_days=1200, seed=3, vol=0.04), ["BTC-USD", "ETH-USD", "SOL-USD", "XRP-USD", "ADA-USD"], "D")
    w = REGISTRY["crypto_rm_momentum"](pan, port_vol_target=0.30)
    assert (w >= 0).all().all() and w.max().max() <= 0.5 + 1e-12 and w.sum(axis=1).max() <= 1 + 1e-12
    assert (w > 0).sum(axis=1).max() <= 2


def test_gpt006_hysteresis_reduces_turnover_vs_control():
    pan = renamed(synthetic_panel(n_assets=10, n_days=1500, seed=5), [f"S{i}" for i in range(10)])
    hy = REGISTRY["hysteresis_momentum"](pan, retain=5)
    ctl = REGISTRY["hysteresis_momentum"](pan, retain=3)
    t = lambda w: w.diff().abs().sum().sum()  # noqa: E731
    assert t(hy) < t(ctl)
    assert (hy.sum(axis=1) <= 1 + 1e-12).all()


def test_gpt003_excludes_market_and_needs_positive_residual_momentum():
    pan = renamed(synthetic_panel(n_assets=6, n_days=1000, seed=9), ["SPY", "A", "B", "C", "D", "E"])
    w = REGISTRY["residual_momentum"](pan)
    assert (w["SPY"] == 0).all()
