"""Hypothesis registry, experiment log and research queue.

Source of truth is plain files in git (reviewable diffs):
  config/hypotheses.yaml          registered hypotheses (pre-registration)
  results/experiments.jsonl       append-only log of every experiment, pass or fail
  results/state.json              global trial counter, holdout openings, statuses
DuckDB queries these files for reports.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent
CFG = ROOT / "config"
RES = ROOT / "results"
EXP = RES / "experiments.jsonl"
STATE = RES / "state.json"

RETEST_DAYS = 180
TERMINAL = {"rejected_screen", "rejected_validation", "rejected_wf", "rejected_holdout", "retired"}
STAGE_ORDER = ["registered", "rejected_screen", "rejected_wf", "rejected_validation", "validated_wf_biased", "validated_wf",
               "rejected_holdout", "validated_holdout", "paper_trading", "degraded", "retired"]


def load_config():
    uni = yaml.safe_load((CFG / "universes.yaml").read_text())
    hyps = yaml.safe_load((CFG / "hypotheses.yaml").read_text())["hypotheses"]
    auto = RES / "auto_hypotheses.yaml"
    if auto.exists():
        hyps += yaml.safe_load(auto.read_text()) or []
    for h in hyps:
        u = uni["universes"][h["universe"]]
        h["universe_symbols"] = u["symbols"]
        h["asset_class"] = u["asset_class"]
        h["survivorship_biased"] = u.get("survivorship_biased", False)
    return uni, hyps


def load_state() -> dict:
    if STATE.exists():
        return json.loads(STATE.read_text())
    return {"total_trials": 0, "trial_sr": [], "holdout_openings": [], "status": {},
            "promoted": {}, "cycles": 0, "family_results": {}, "tested_on": {}}


def save_state(s: dict):
    RES.mkdir(exist_ok=True)
    s["trial_sr"] = s["trial_sr"][-5000:]
    STATE.write_text(json.dumps(s, indent=1, default=str))


def log_experiment(rec: dict):
    RES.mkdir(exist_ok=True)
    rec["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with EXP.open("a") as f:
        f.write(json.dumps(rec, default=_json_default) + "\n")


def _json_default(o):
    if hasattr(o, "item"):
        return o.item()
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return str(o)


def priority(h: dict, state: dict) -> float:
    """Expected information value per unit of compute.
    = prior x uncertainty bonus x family-learning adjustment / log(grid size)."""
    st = state["status"].get(h["id"], h.get("status", "registered"))
    if st == "blocked_data" or not h.get("strategy"):
        return 0.0
    if st in TERMINAL or st == "error":
        # re-test with the extra data only after RETEST_DAYS; low priority, trials still counted
        last = state.get("tested_on", {}).get(h["id"])
        if st == "error" or (last and (date.today() - date.fromisoformat(last)).days >= RETEST_DAYS):
            return round(0.2 * h.get("prior", 0.2), 4)
        return 0.0
    if st in ("validated_holdout", "paper_trading", "validated_wf_biased"):
        return 0.0  # monitored by paper trading, not re-tested
    p = h.get("prior", 0.2)
    info = 4 * p * (1 - p)  # entropy-like: most informative when outcome is uncertain
    fam = state["family_results"].get(h["family"], {"pass": 0, "fail": 0})
    learn = (1 + fam["pass"]) / (1 + fam["pass"] + 0.5 * fam["fail"])
    n = 1
    for v in (h.get("params") or {}).values():
        n *= len(v)
    stage_bonus = 1.5 if st == "validated_wf" else 1.0  # finish what passed
    return round((0.5 * p + 0.5 * info) * learn * stage_bonus / math.log(2 + n), 4)


def queue(hyps: list[dict], state: dict) -> list[dict]:
    q = [(priority(h, state), h) for h in hyps]
    return [h for p, h in sorted(q, key=lambda x: -x[0]) if p > 0]


def query(sql: str):
    con = duckdb.connect()
    if EXP.exists():
        con.execute(f"CREATE VIEW exp AS SELECT * FROM read_json_auto('{EXP}', format='newline_delimited')")
    return con.execute(sql).df()


def register_followup(parent: dict, universe: str, existing_ids: set) -> dict | None:
    """Auto-register a transfer test: does a validated edge also hold in a related universe?
    Out-of-universe replication is a test of the original idea, not a new parameter search."""
    hid = f"{parent['id']}-T-{universe}"
    if hid in existing_ids:
        return None
    h = {k: parent[k] for k in ("family", "strategy", "params", "prior") if k in parent}
    h.update(id=hid, universe=universe, parent=parent["id"],
             statement=f"Replication of {parent['id']} in {universe}")
    auto = RES / "auto_hypotheses.yaml"
    cur = (yaml.safe_load(auto.read_text()) if auto.exists() else None) or []
    cur.append(h)
    auto.write_text(yaml.safe_dump(cur, sort_keys=False))
    return h


def requeue(ids: list[str], reason: str):
    """Send hypotheses back to the queue after an engine fix. History and trial counts are kept,
    so the re-test is still penalized for every earlier trial."""
    st = load_state()
    for i in ids:
        st["status"][i] = "registered"
        st["promoted"].pop(i, None)
        log_experiment({"hypothesis_id": i, "stage": "requeued", "reason": reason})
    save_state(st)
