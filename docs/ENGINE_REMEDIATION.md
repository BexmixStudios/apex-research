# Engine remediation: v1 → v2.1.0

| Version | Commit (branch `research/independent-alpha-expansion-v1`) | What changed | Results status |
|---|---|---|---|
| 1.x | `9694c71` (main, v0.3.0) | Baseline | Preserved in `results/baseline/`; records without `engine_version` |
| 2.0.0 | `c62bf24`…`344c560` | Exact accounting, next-open fills, drift, liquidity, statistics fixes, fail-closed validation, volatility-matched SPA, risk gate, reconstructed walk-forward, holdout ledger, NYSE calendar, strategy corrections | **Superseded.** Walk-forward included pre-activity warm-up bars as training/OOS data. Records kept, flagged by `engine_version` |
| 2.0.1 | `0e43a05` | Walk-forward starts at the first active bar; PBO tolerates inactive halves | Superseded by 2.1.0; records kept |
| 2.1.0 | `d96f685` | Red-team fixes: trade P&L on committed capital and correct flip attribution; gates for cost stress (ETF 2×, crypto 95 bps per side), one-bar fill delay and SPA against the asset-class default benchmark; holdout never reopened, with a pseudo-holdout class; market-on-close is exploratory unless flagged pre-close; liquidity never uses the fill bar's volume; zero-volume bars allow exits; retries touch only pending assets | Current |

Accounting changes outside the engine (registry):
- `hypothesis_version` now hashes the strategy's source code and its helpers, the resolved universe
  symbols, capital and the holdout start, along with the registry fields.
- A requeue counts trials by default. It needs positive evidence (a baseline commit or the last recorded
  version) to treat a run as a replication, and fails if the baseline commit cannot be read.
- Retroactive correction: +79 trials for 28 hypotheses whose strategy code changed between v1 and v2.
  The global count is now 232.

## Files

| File | Change |
|---|---|
| `apex/backtest.py` | Rewritten simulator (`simulate`), cost scenarios, `periods_per_year`, closed-trade accounting |
| `apex/stats.py` | Drawdown from initial capital, drawdown duration/under-water, bounded stationary bootstrap, risk of ruin (breach / impairment / wipe-out), constant-series guards, PBO guard |
| `apex/validation.py` | Stitched walk-forward, fail-closed test statuses, volatility-matched SPA, risk classes and gate, cost/fill-delay stress, default-benchmark SPA, holdout rules |
| `apex/registry.py` | Holdout ledger, code-aware versions, replication accounting, `versions_at` |
| `apex/research.py` | Engine version, SHA, attribution and replication on every record; per-hypothesis benchmark; comparators |
| `apex/report.py` | Leaderboard columns, `engine_comparison.csv` |
| `apex/calendar.py` | NYSE session calendar (new) |
| `apex/strategies/__init__.py` | Live-asset sizing, rank ties, annualization, NYSE calendar for calendar strategies, GPT001–GPT006 |
| `apex/legacy_v1.py` | Frozen v1 code, used only by the audit reproductions |
| `apex/paper.py` | Bootstrap bounds, next-open fills |
| `config/universes.yaml` | Crypto flagged survivorship-biased; `cross_asset` universe |
| `.github/workflows/research.yml` | `max` input; results pushed to the dispatching branch |
| `scripts/calibration.py` | Synthetic calibration (new) |

## Tests

| Suite | Count | Covers |
|---|---|---|
| `tests/test_engine.py` | 48 | Original suite (look-ahead for every strategy, costs, statistics, calibration on noise/planted edge, sessions, funding, calendar) |
| `tests/test_engine_v2.py` | 31 | Timing, exact compounding, drift, flat/rising/falling markets, extreme spread, missing data, inception, zero liquidity and partial fills, leverage and liquidation, crypto calendar, closed trades and flips, walk-forward transitions and warm-up, drawdown, bootstrap horizons and edge cases, risk of ruin, constant returns, fail-closed, volatility-matched SPA, risk class, 2.1.0 gates, market-on-close |
| `tests/test_gpt_strategies.py` | 11 | GPT001–006 causality (truncation at 3 dates), activity and specification constraints |
| `tests/test_audit_v1_repro.py` | 4 | v1 defects reproduced against the frozen copy |

Total: 94 passing (`python -m pytest -q tests`).
