# Research operations

## Infrastructure (unchanged, free tier: configuration A)

| Piece | Schedule | What it does |
|---|---|---|
| GitHub Actions `research-cycle` | Weekdays 22:17 UTC; Saturday 14:43 UTC (long budget); `workflow_dispatch` with `budget` and `max` inputs | Tests (release gate) → data download and validation → research cycle → privacy check → commits results to the branch that ran |
| GitHub Actions `data-source-probe` | Manual | Checks which free data sources the runner can reach |
| Claude scheduled task: weekly executive report | Weekly | Reads the public repo's results and writes a private Google Doc report. Read-only on GitHub and on every brokerage account. |

No duplicate workflows were added. The only workflow change is a `max` input on manual dispatch and
pushing results to the dispatching branch, so that research branches never write to `main`.

## Cycles

**Daily (automated, Actions):** data availability and validation (`results/data_quality.json`,
`altdata_quality.json`), pre-registered experiments within the time budget, trial ledger, holdout ledger,
paper trading and degradation, leaderboard, report. A failed test suite blocks the cycle.

**Weekly (Claude scheduled task):** executive report in the private Drive folder: headline counts,
validated results, paper trading (SIMULATED), changes, bottlenecks, workflow health (incident if no
successful cycle in 3 days).

**Monthly (proposed, not yet scheduled):** research productivity, strategy decay (paper vs walk-forward),
correlation changes across streams, benchmark performance, model stability (parameter-stability scores),
portfolio stress, infrastructure cost, reprioritized backlog. This needs owner approval because it adds
a scheduled task.

Do not redesign a strategy after one bad week. A changed strategy is a new hypothesis version and needs
full revalidation.

## Scheduler (apex/registry.py::priority)

Priority = (0.5 × prior + 0.5 × outcome-uncertainty) × family-learning adjustment / log(grid size).
Blocked hypotheses score 0. Rejected hypotheses are re-tested at low priority after 180 days of new data.
Preliminary CAGR is never an input.

## Ledgers (append-only)

- `results/experiments.jsonl`: one record per experiment. Fields: hypothesis id and version, engine
  version, git SHA, attribution, registration date, replication flag, trials added, benchmark, fill, cost
  model, holdout status, every test status, gross/net metrics (screen and walk-forward), cost stress, risk
  class, bootstrap, comparators, failure reasons, promotion status, red-team status.
- `results/holdout_ledger.jsonl`: one line per holdout opening.
- `results/state.json`: global trial count, statuses, engine version per hypothesis, pending replications.
- `results/baseline/`: the engine v1 baseline, which is never modified.

Price data is not stored in git (Actions cache). Experiments are reproducible from the git SHA plus the
data source and date range. Dataset hashes for the cached raw files are a known gap (§Backlog).

## Continuation instructions

```
python -m pytest -q tests                      # 88 tests, must pass
python -m apex.cli queue                       # what runs next
gh workflow run research.yml --ref <branch> -f budget=5000 -f max=60   # or the gh api dispatch
python -m apex.cli requeue-engine --baseline-sha <sha>   # after any future engine revision
python scripts/calibration.py                  # re-check false positives / power after engine changes
```

## Backlog (persistent)

| Item | Type | Blocker / next step |
|---|---|---|
| H022v2 (vol filter), H013v2 (true lead-lag with IWM), H004v2/H020v2 (price vs MA; BTC/ETH only), H109v2 (equity ETFs only), H017v2 (exposure-normalized ensemble), H113v2 (AGG, month-end) | Corrected re-registrations from AUD-017 | Register as new versions (trials count) |
| GPT006 calibrated-advantage variant | New hypothesis | Needs a score-to-expected-return calibration design |
| Measured crypto spreads | Data | Owner decision: periodic private quote sampling |
| H101 PEAD, H107 index rebalancing | Blocked | SEC EDGAR contact email as a private Actions secret (owner) |
| H108 / survivorship-free stocks | Blocked | Point-in-time constituents source |
| H102, H104 intraday | Accumulating | 5-minute archive since 2026-12-08, about 2 years needed |
| Dataset hashes for cached prices | Reproducibility | Write per-file hashes into `data_quality.json` each run |
| Portfolio module calendars (AUD-010 residual) | Engineering | Align mixed 252/365 streams |
| Monthly review task | Operations | Owner approval |
