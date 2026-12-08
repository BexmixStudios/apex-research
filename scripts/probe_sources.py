"""Check which free public data sources the GitHub runner can reach (status + history depth only)."""
import json, time, urllib.request, urllib.error
from pathlib import Path

UA = "apex-research-bot apex-research-bot@users.noreply.github.com"
now = int(time.time() * 1000)
old = now - 4 * 365 * 86400 * 1000
PROBES = {
    "binance_funding": f"https://fapi.binance.com/fapi/v1/fundingRate?symbol=BTCUSDT&startTime={old}&limit=1000",
    "bybit_funding": f"https://api.bybit.com/v5/market/funding/history?category=linear&symbol=BTCUSDT&startTime={old}&endTime={old + 150*86400*1000}&limit=200",
    "okx_funding": "https://www.okx.com/api/v5/public/funding-rate-history?instId=BTC-USDT-SWAP&limit=100",
    "bitmex_funding": "https://www.bitmex.com/api/v1/funding?symbol=XBTUSD&count=500&reverse=false",
    "deribit_funding": f"https://www.deribit.com/api/v2/public/get_funding_rate_history?instrument_name=BTC-PERPETUAL&start_timestamp={old}&end_timestamp={old + 30*86400*1000}",
    "hyperliquid_funding": None,
    "sec_submissions": "https://data.sec.gov/submissions/CIK0000320193.json",
    "yahoo_1h": "https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=730d&interval=1h",
    "yahoo_5m": "https://query1.finance.yahoo.com/v8/finance/chart/SPY?range=60d&interval=5m",
    "yahoo_earnings": "https://query1.finance.yahoo.com/v1/finance/search?q=AAPL",
}
out = {}
for name, url in PROBES.items():
    try:
        if name == "hyperliquid_funding":
            req = urllib.request.Request("https://api.hyperliquid.xyz/info", method="POST", headers={"Content-Type": "application/json", "User-Agent": UA},
                                         data=json.dumps({"type": "fundingHistory", "coin": "BTC", "startTime": old}).encode())
        else:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            info = {"status": r.status, "bytes": len(body)}
            try:
                js = json.loads(body)
                if isinstance(js, list):
                    info["items"] = len(js)
                elif isinstance(js, dict):
                    for k in ("result", "data"):
                        v = js.get(k)
                        if isinstance(v, list):
                            info["items"] = len(v)
                        elif isinstance(v, dict) and isinstance(v.get("list"), list):
                            info["items"] = len(v["list"])
                    if "filings" in js:
                        info["recent_filings"] = len(js["filings"]["recent"]["form"])
                    if "chart" in js:
                        info["bars"] = len(js["chart"]["result"][0].get("timestamp", []))
            except Exception:
                pass
    except urllib.error.HTTPError as e:
        info = {"status": e.code, "error": str(e.reason)[:80]}
    except Exception as e:
        info = {"status": None, "error": repr(e)[:120]}
    out[name] = info
    print(name, info)
Path("results").mkdir(exist_ok=True)
Path("results/source_probe.json").write_text(json.dumps(out, indent=1))
