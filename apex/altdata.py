"""Alternative data: perpetual-futures funding rates (Deribit) and an intraday bar archive (Yahoo).

Funding: Deribit public API, hourly `interest_1h`, summed per UTC day (known at day end,
so it is causal under the close-to-close convention). Stored in data/raw/alt (Actions cache).

Intraday: Yahoo only serves 60 days of 5-minute bars, so each run appends the latest window
to data/intraday/<SYM>.parquet, which is committed (public market data only). History grows
by about 252 days a year; intraday hypotheses become testable once enough has accumulated.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ALT = ROOT / "data" / "raw" / "alt"
INTRADAY = ROOT / "data" / "intraday"
UA = {"User-Agent": "apex-research-bot apex-research-bot@users.noreply.github.com"}


def _get(url, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read())


def fetch_deribit_funding(instrument: str = "BTC-PERPETUAL", start: str = "2018-09-01") -> pd.Series:
    ALT.mkdir(parents=True, exist_ok=True)
    f = ALT / f"funding_{instrument.split('-')[0]}.parquet"
    have = pd.read_parquet(f)["funding"] if f.exists() else pd.Series(dtype=float)
    t0 = int(pd.Timestamp(have.index[-1] if len(have) else start, tz="UTC").timestamp() * 1000)
    now = int(time.time() * 1000)
    step = 30 * 86400 * 1000
    rows = []
    while t0 < now:
        url = ("https://www.deribit.com/api/v2/public/get_funding_rate_history"
               f"?instrument_name={instrument}&start_timestamp={t0}&end_timestamp={min(t0 + step, now)}")
        rows += _get(url).get("result", [])
        t0 += step
        time.sleep(0.15)
    if rows:
        df = pd.DataFrame(rows)
        df["date"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True).dt.tz_localize(None).dt.normalize()
        new = df.groupby("date")["interest_1h"].sum().rename("funding")
        counts = df.groupby("date").size()
        new = new[counts >= 20]  # drop partial days (e.g. today)
        have = pd.concat([have[~have.index.isin(new.index)], new]).sort_index()
    have.to_frame("funding").to_parquet(f)
    return have


def load_funding() -> dict[str, pd.Series]:
    out = {}
    for f in ALT.glob("funding_*.parquet"):
        out[f.stem.split("_")[1] + "-USD"] = pd.read_parquet(f)["funding"]
    return out


def archive_intraday(symbols: list[str], interval: str = "5m", rng: str = "60d") -> dict:
    INTRADAY.mkdir(parents=True, exist_ok=True)
    report = {}
    for s in symbols:
        try:
            js = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range={rng}&interval={interval}")
            r = js["chart"]["result"][0]
            q = r["indicators"]["quote"][0]
            df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")},
                              index=pd.to_datetime(r["timestamp"], unit="s", utc=True)).dropna(subset=["close"])
            f = INTRADAY / f"{s}.parquet"
            if f.exists():
                old = pd.read_parquet(f)
                df = pd.concat([old[~old.index.isin(df.index)], df]).sort_index()
            df.to_parquet(f)
            report[s] = {"bars": len(df), "first": str(df.index[0].date()), "last": str(df.index[-1].date())}
        except Exception as e:  # noqa: BLE001
            report[s] = {"error": repr(e)[:100]}
        time.sleep(0.3)
    return report
