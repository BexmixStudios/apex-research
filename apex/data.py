"""Historical data acquisition, validation and normalization.

Prices are stored as one Parquet file per symbol under data/raw, and a validated,
aligned close/open/volume panel is built from them. Providers are pluggable; the
default is Yahoo's public chart endpoint (adjusted closes), with Stooq as fallback.
Network access is only needed on the research runner (GitHub Actions).
"""
from __future__ import annotations

import io
import json
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
UA = {"User-Agent": "Mozilla/5.0 (apex-research)"}


# ---------------------------------------------------------------- providers
def _get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_yahoo(symbol: str, start: str = "2000-01-01") -> pd.DataFrame:
    p1 = int(pd.Timestamp(start, tz="UTC").timestamp())
    p2 = int(time.time())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
           f"?period1={p1}&period2={p2}&interval=1d&events=div%2Csplit&includeAdjustedClose=true")
    js = json.loads(_get(url))["chart"]["result"][0]
    q = js["indicators"]["quote"][0]
    adj = js["indicators"].get("adjclose", [{}])[0].get("adjclose", q["close"])
    idx = pd.to_datetime(js["timestamp"], unit="s").normalize()
    df = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"],
                       "close": q["close"], "adj_close": adj, "volume": q["volume"]}, index=idx)
    df.index.name = "date"
    return df


def fetch_stooq(symbol: str, start: str = "2000-01-01") -> pd.DataFrame:
    s = symbol.lower().replace("-usd", "usd")
    s = s if "usd" in s else f"{s}.us"
    raw = _get(f"https://stooq.com/q/d/l/?s={s}&i=d")
    df = pd.read_csv(io.BytesIO(raw), parse_dates=["Date"]).rename(columns=str.lower)
    df = df.set_index("date")
    df["adj_close"] = df["close"]  # Stooq closes are already split/dividend adjusted
    return df.loc[start:]


PROVIDERS = {"yahoo": fetch_yahoo, "stooq": fetch_stooq}


# --------------------------------------------------------------- validation
@dataclass
class DataReport:
    symbol: str
    rows: int = 0
    issues: list[str] = field(default_factory=list)
    ok: bool = True


def validate(df: pd.DataFrame, symbol: str, max_jump: float = 0.5) -> tuple[pd.DataFrame, DataReport]:
    """Clean a single-symbol OHLCV frame and report every fix made."""
    rep = DataReport(symbol)
    df = df.copy().sort_index()
    if df.index.has_duplicates:
        rep.issues.append(f"{df.index.duplicated().sum()} duplicate dates removed")
        df = df[~df.index.duplicated(keep="last")]
    px = ["open", "high", "low", "close", "adj_close"]
    bad = (df[px] <= 0).any(axis=1) | df[["close", "adj_close"]].isna().any(axis=1)
    if bad.any():
        rep.issues.append(f"{int(bad.sum())} rows with missing/non-positive prices removed")
        df = df[~bad]
    # repair inconsistent OHLC (high below close etc.) rather than drop
    hi = df[["open", "close", "high"]].max(axis=1)
    lo = df[["open", "close", "low"]].min(axis=1)
    fixes = int(((df["high"] != hi) | (df["low"] != lo)).sum())
    if fixes:
        rep.issues.append(f"{fixes} OHLC inconsistencies repaired")
        df["high"], df["low"] = hi, lo
    r = df["adj_close"].pct_change()
    jumps = r.abs() > max_jump
    if jumps.any():
        rep.issues.append(f"{int(jumps.sum())} daily moves >{max_jump:.0%} flagged (check corporate actions)")
    stale = (df["adj_close"].diff() == 0).rolling(5).sum() >= 5
    if stale.any():
        rep.issues.append(f"{int(stale.sum())} days inside 5+ day flat-price runs (stale data)")
    df["volume"] = df["volume"].fillna(0)
    rep.rows = len(df)
    rep.ok = rep.rows > 250
    if not rep.ok:
        rep.issues.append("fewer than 250 rows: excluded")
    return df, rep


def acquire(symbols: list[str], start: str = "2000-01-01", refresh: bool = True,
            providers=("yahoo", "stooq"), data_dir: Path = DATA_DIR) -> list[DataReport]:
    raw = data_dir / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    reports = []
    for sym in symbols:
        f = raw / f"{sym}.parquet"
        if f.exists() and not refresh:
            continue
        df, err = None, None
        for p in providers:
            try:
                df = PROVIDERS[p](sym, start)
                break
            except Exception as e:  # noqa: BLE001 - try next provider
                err = f"{p}: {e}"
        if df is None:
            reports.append(DataReport(sym, issues=[f"download failed ({err})"], ok=False))
            continue
        df, rep = validate(df, sym)
        if rep.ok:
            df.to_parquet(f)
        reports.append(rep)
        time.sleep(0.3)
    return reports


# -------------------------------------------------------------------- panel
@dataclass
class Panel:
    """Aligned daily panel. close = adjusted close (total-return basis)."""
    close: pd.DataFrame
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    volume: pd.DataFrame
    meta: dict = field(default_factory=dict)

    @property
    def returns(self) -> pd.DataFrame:
        return self.close.pct_change(fill_method=None)

    @property
    def dollar_volume(self) -> pd.DataFrame:
        return (self.close * self.volume).rolling(20, min_periods=5).mean()

    def slice(self, start=None, end=None) -> "Panel":
        f = lambda d: d.loc[start:end]  # noqa: E731
        return Panel(f(self.close), f(self.open), f(self.high), f(self.low), f(self.volume), self.meta)

    def subset(self, cols) -> "Panel":
        cols = [c for c in cols if c in self.close.columns]
        keep = self.close[cols].notna().any(axis=1)  # drop dates none of these trade (e.g. weekends for ETFs)
        f = lambda d: d.loc[keep, cols]  # noqa: E731
        return Panel(f(self.close), f(self.open), f(self.high), f(self.low), f(self.volume), self.meta)


def load_panel(symbols: list[str] | None = None, data_dir: Path = DATA_DIR) -> Panel:
    raw = data_dir / "raw"
    files = sorted(raw.glob("*.parquet"))
    frames = {f.stem: pd.read_parquet(f) for f in files if symbols is None or f.stem in symbols}
    if not frames:
        raise FileNotFoundError(f"no data in {raw}; run `python -m apex.cli data`")
    # adjust OHLC by the same factor as the adjusted close (dividends/splits)
    out = {k: {} for k in ("close", "open", "high", "low", "volume")}
    for s, df in frames.items():
        k = df["adj_close"] / df["close"]
        out["close"][s] = df["adj_close"]
        for c in ("open", "high", "low"):
            out[c][s] = df[c] * k
        out["volume"][s] = df["volume"]
    p = {c: pd.DataFrame(v).sort_index() for c, v in out.items()}
    return Panel(**p, meta={"source": "raw parquet", "symbols": list(frames)})


def synthetic_panel(n_assets: int = 12, n_days: int = 2520, seed: int = 0,
                    drift: float = 0.0003, vol: float = 0.015, edge: dict | None = None) -> Panel:
    """Random-walk market for testing. `edge` can plant a known effect:
    {'kind': 'momentum', 'strength': 0.05} makes 20-day past return predictive."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2012-01-02", periods=n_days)
    cols = [f"SYN{i:02d}" for i in range(n_assets)]
    common = rng.normal(0, vol * 0.6, n_days)
    eps = rng.normal(drift, vol * 0.8, (n_days, n_assets)) + common[:, None]
    if edge and edge.get("kind") == "momentum":
        s = edge.get("strength", 0.05)
        for t in range(21, n_days):
            past = eps[t - 20:t].sum(axis=0)
            eps[t] += s * (past - past.mean()) / 20
    close = pd.DataFrame(100 * np.exp(np.cumsum(eps, axis=0)), idx, cols)
    gap = rng.normal(0, vol * 0.3, (n_days, n_assets))
    opn = close.shift(1).fillna(close.iloc[0]) * np.exp(gap)
    hi = np.maximum(opn, close) * (1 + np.abs(rng.normal(0, vol * 0.3, (n_days, n_assets))))
    lo = np.minimum(opn, close) * (1 - np.abs(rng.normal(0, vol * 0.3, (n_days, n_assets))))
    volu = pd.DataFrame(rng.integers(1e6, 5e6, (n_days, n_assets)), idx, cols).astype(float)
    return Panel(close, opn, pd.DataFrame(hi, idx, cols), pd.DataFrame(lo, idx, cols), volu,
                 {"source": "synthetic", "seed": seed, "edge": edge})
