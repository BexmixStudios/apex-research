"""Command line: python -m apex.cli {data|cycle|report|queue|selftest}"""
from __future__ import annotations

import argparse
import json
import sys

from . import registry


def main(argv=None):
    ap = argparse.ArgumentParser("apex")
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("data", help="download + validate historical data")
    d.add_argument("--universe", nargs="*")
    d.add_argument("--no-refresh", action="store_true")
    c = sub.add_parser("cycle", help="run one research cycle")
    c.add_argument("--budget", type=float, default=1500)
    c.add_argument("--max", type=int, default=12)
    sub.add_parser("queue", help="show the research queue")
    sub.add_parser("selftest", help="run the engine on synthetic markets with known answers")
    rq = sub.add_parser("requeue-engine", help="queue all tested hypotheses for replication under the current engine")
    rq.add_argument("--reason", default="engine revision")
    rq.add_argument("--baseline-sha", help="git commit whose hypothesis definitions were already tested")
    a = ap.parse_args(argv)
    registry.RES.mkdir(parents=True, exist_ok=True)

    if a.cmd == "data":
        from .data import acquire
        uni, _ = registry.load_config()
        names = a.universe or list(uni["universes"])
        syms = sorted({s for n in names for s in uni["universes"][n]["symbols"]})
        reps = acquire(syms, uni["data_start"], refresh=not a.no_refresh)
        out = [{"symbol": r.symbol, "rows": r.rows, "ok": r.ok, "issues": r.issues} for r in reps]
        (registry.RES / "data_quality.json").write_text(json.dumps(out, indent=1))
        from . import altdata
        alt = {}
        for inst in ("BTC-PERPETUAL", "ETH-PERPETUAL"):
            try:
                f = altdata.fetch_deribit_funding(inst)
                alt[inst] = {"days": len(f), "first": str(f.index[0].date()), "last": str(f.index[-1].date())}
            except Exception as e:  # noqa: BLE001
                alt[inst] = {"error": repr(e)[:100]}
        alt["intraday_5m"] = altdata.archive_intraday(uni.get("intraday_archive", []))
        (registry.RES / "altdata_quality.json").write_text(json.dumps(alt, indent=1))
        print("alt data:", {k: v for k, v in alt.items() if k != "intraday_5m"})
        bad = [r for r in out if not r["ok"]]
        print(f"{len(out) - len(bad)}/{len(out)} symbols ok", *(f"  {b['symbol']}: {b['issues']}" for b in bad), sep="\n")
    elif a.cmd == "cycle":
        from .research import cycle
        s = cycle(budget_s=a.budget, max_experiments=a.max)
        print(json.dumps({k: s[k] for k in ("ran", "next_queue", "seconds")}, indent=1))
    elif a.cmd == "queue":
        _, hyps = registry.load_config()
        st = registry.load_state()
        for h in hyps:
            print(f"{registry.priority(h, st):7.4f}  {h['id']:<22} {st['status'].get(h['id'], h.get('status', 'registered')):<20} {h['family']}")
    elif a.cmd == "requeue-engine":
        from .backtest import ENGINE_VERSION
        base = registry.versions_at(a.baseline_sha) if a.baseline_sha else None
        ids = registry.requeue_for_engine(ENGINE_VERSION, a.reason, base)
        print(f"queued {len(ids)} replications under engine {ENGINE_VERSION}")
    elif a.cmd == "selftest":
        import pytest
        sys.exit(pytest.main(["-q", "tests"]))


if __name__ == "__main__":
    main()
