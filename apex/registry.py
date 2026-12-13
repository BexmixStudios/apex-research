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
HOLDOUT_LEDGER = RES / "holdout_ledger.jsonl"   # append-only, never rewritten

RETEST_DAYS = 180
TERMINAL = {"rejected_screen", "rejected_validation", "rejected_wf", "rejected_holdout", "rejected_risk",
            "exploratory_only", "retired"}
STAGE_ORDER = ["registered", "rejected_screen", "rejected_wf", "rejected_validation", "rejected_risk", "exploratory_only",
               "validated_wf_biased", "validated_wf", "rejected_holdout", "validated_holdout", "paper_trading",
               "degraded", "retired"]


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


def git_sha() -> str:
    import os
    import subprocess
    if os.environ.get("GITHUB_SHA"):
        return os.environ["GITHUB_SHA"]
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def hypothesis_version(h: dict) -> str:
    """Hash of the pre-registered definition: any change to strategy, universe, grid, session or fill
    is a new hypothesis version whose trials count again."""
    import hashlib
    keys = ("strategy", "universe", "params", "session", "fill", "benchmark", "train_years")
    blob = json.dumps({k: h.get(k) for k in keys}, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


def record_holdout_access(h: dict, params: dict, engine_version: str):
    """Append one line per holdout opening. Never edited; earlier openings stay visible."""
    st = load_state()
    prior = [o for o in st.get("holdout_openings", []) if o["id"] == h["id"]]
    row = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "hypothesis_id": h["id"],
           "hypothesis_version": hypothesis_version(h), "registered": str(h.get("registered", "unknown")),
           "params_frozen": params, "engine_version": engine_version, "git_sha": git_sha(),
           "previous_openings": len(prior), "unseen": len(prior) == 0,
           "holdout_class": "pseudo_historical (period already lived through by designers)"}
    RES.mkdir(exist_ok=True)
    with HOLDOUT_LEDGER.open("a") as f:
        f.write(json.dumps(row, default=str) + "\n")


def requeue_for_engine(engine_version: str, reason: str, baseline_versions: dict | None = None) -> list[str]:
    """Queue every tested hypothesis for a correction-driven REPLICATION under a new engine version.
    A replication keeps the definition that was already tested (same hypothesis_version as in
    `baseline_versions`), so its already-counted trials are not added again. A hypothesis whose
    definition changed since the baseline is re-tested as a NEW version and its trials count."""
    _, hyps = load_config()
    st = load_state()
    pend = st.setdefault("replication_pending", {})
    ids = []
    for h in hyps:
        cur = st["status"].get(h["id"])
        if cur is None or cur in ("blocked_data",) or not h.get("strategy"):
            continue
        if st.get("engine_versions", {}).get(h["id"]) == engine_version:
            continue
        if h["id"] in pend:       # already queued (keep its original replication/new-version decision)
            st["status"][h["id"]] = "registered"
            continue
        base_v = (baseline_versions or {}).get(h["id"], hypothesis_version(h))
        pend[h["id"]] = {"hypothesis_version": base_v, "engine_version": engine_version,
                         "previous_stage": cur, "definition_changed": base_v != hypothesis_version(h)}
        st["status"][h["id"]] = "registered"
        st["promoted"].pop(h["id"], None)
        log_experiment({"hypothesis_id": h["id"], "stage": "requeued", "reason": reason,
                        "engine_version": engine_version, "previous_stage": cur,
                        "definition_changed": pend[h["id"]]["definition_changed"]})
        ids.append(h["id"])
    save_state(st)
    return ids


def versions_at(sha: str) -> dict:
    """hypothesis_version of every hypothesis as registered at git commit `sha`."""
    import subprocess
    out = {}
    for f in ("config/hypotheses.yaml", "results/auto_hypotheses.yaml"):
        txt = subprocess.run(["git", "show", f"{sha}:{f}"], capture_output=True, text=True, cwd=ROOT).stdout
        for h in ((yaml.safe_load(txt) or {}) if txt else {}) and (
                yaml.safe_load(txt)["hypotheses"] if f.startswith("config") else yaml.safe_load(txt)) or []:
            out[h["id"]] = hypothesis_version(h)
    return out
