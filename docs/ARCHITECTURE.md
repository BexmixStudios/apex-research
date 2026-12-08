# APEX research platform: architecture and decisions

Version 0.1.0 · 2026-12-08 · research and simulation only. This repository contains **no order execution code**.

## 1. Components (separated by design)

| Component | Where | Status |
|---|---|---|
| Data acquisition + validation (`apex/data.py`) | GitHub Actions runner | Built, tested on synthetic data; live download runs on first Actions cycle |
| Hypothesis registry + research queue (`apex/registry.py`, `config/hypotheses.yaml`) | repo | Built, tested |
| Strategy library, 17 strategies (`apex/strategies`) | repo | Built; every strategy passes the causality test |
| Backtester + cost/slippage/liquidity model (`apex/backtest.py`) | repo | Built, tested |
| Validation: screen → walk-forward → DSR/PBO/SPA/bootstrap → locked holdout (`apex/validation.py`, `apex/stats.py`) | repo | Built, calibrated (Section 4) |
| Regime engine, champion rule model vs challenger Gaussian mixture (`apex/regime.py`) | repo | Built, tested |
| Portfolio research: equal, inverse-vol, HRP, min-variance, ¼-Kelly, vol targeting (`apex/portfolio.py`) | repo | Built, exercised end-to-end |
| Paper trading + degradation detection (`apex/paper.py`) | repo | Built; forward record starts at promotion |
| Reporting: leaderboard, executive report (`apex/report.py`) | repo → Google Drive | Built; Drive sync via a Claude scheduled task (needs GitHub link) |
| Live execution | **not in this system** | Out of scope by design |

## 2. Technology decisions

| Option | Decision | Reason |
|---|---|---|
| vectorbt | Not used | Fast, but the open-source edition is in maintenance mode (new work goes to the paid PRO edition) and its numba stack is heavy on CI. A ~150-line numpy/pandas vectorized engine fits portfolio-weight strategies and is fully auditable. |
| Backtrader | Not used | Event-driven and slow for parameter grids; effectively unmaintained. |
| QuantConnect LEAN | Deferred | Best for intraday and event strategies with realistic fills, but it needs .NET/Docker and its data. Revisit when intraday hypotheses (H102–H104) get data. The weights-based interface makes a later port straightforward. |
| Optuna | Deferred | Grid search is used on purpose: small, pre-registered grids keep the trial count honest for the Deflated Sharpe Ratio. Optuna comes in when the ML hypotheses need larger searches, and every trial will still be counted. |
| scikit-learn | Used | ML classifiers, Gaussian mixture regimes. |
| DuckDB | Used | Queries over the append-only experiment log. |
| Polars | Not needed yet | Panel sizes (≤100 symbols × 25 years) are small; pandas is fine. |
| Parquet + JSONL in git | Used | Reviewable history and no database server to maintain. Migrates to Postgres unchanged if a VM is added. |

## 3. Statistical integrity safeguards

- **Look-ahead:** the backtester shifts weights by one bar. A test scrambles all prices after day *k* for every strategy and asserts that no weight before *k* changes (`test_no_lookahead`).
- **Data leakage (ML):** purged walk-forward. Training labels end `horizon + embargo` days before each prediction.
- **Selection / multiple testing:** a global trial counter covers every parameter set ever tried. The Deflated Sharpe Ratio uses that count and the cross-trial Sharpe variance. Other checks: PBO via CSCV, Hansen's SPA and White's Reality Check against the benchmark, and stationary block bootstrap confidence intervals.
- **Overfitting:** small pre-registered grids, walk-forward parameter stability is reported, and a locked holdout (from 2023-01-01) is opened once per hypothesis with every opening logged.
- **Survivorship:** ETF universes first. The single-stock universe is flagged `survivorship_biased` and can't be promoted until point-in-time constituents are available.
- **Costs:** half-spread plus square-root impact by asset class (crypto 25 bps half-spread for Robinhood's markup), borrow cost on shorts, and a liquidity cap at 1% of 20-day dollar volume × 5 days. Unknown liquidity means no position.
- **Corporate actions:** adjusted closes; OHLC is rescaled by the same factor; >50% daily jumps are flagged.

## 4. Calibration (synthetic markets with known truth)

| Test | Result |
|---|---|
| 48 experiments on pure random walks (6 strategy families × 8 seeds, holdout opened) | **0 validated** (14 rejected at screen, 6 walk-forward, 28 validation) |
| Planted cross-sectional momentum, strength 0.0 / 0.2 / 0.4 / 0.6 (4 seeds each) | validated 0 / 1 / 3 / 4 of 4 |
| PBO on noise, 8 seeds | mean ≈ 0.5 (correct); planted edge < 0.1 |
| SPA on noise / planted edge | p > 0.05 / p < 0.05 |

## 5. Promotion, suspension, retirement

1. **Screen** (research period, best of grid): Sharpe ≥ 0.4 net, ≥ 20 trades.
2. **Walk-forward OOS** (5-year rolling train, 1-year test): Sharpe ≥ 0.5, PSR ≥ 0.90, ≥ 3 years.
3. **Multiple testing:** DSR ≥ 0.90 with the global trial count, PBO ≤ 0.5, SPA p ≤ 0.10 vs benchmark, bootstrap 5th-percentile CAGR ≥ 0.
4. **Locked holdout:** Sharpe ≥ 0.3. Passing → **paper trading**.
5. **Paper trading:** forward record rebuilt deterministically every cycle. Degradation p < 0.05 vs the walk-forward distribution → **suspended (degraded)**. p < 0.2 → watch.
6. Rejected hypotheses become eligible for a low-priority re-test after 180 days of new data. Re-tests add to the trial count.

Live deployment is never automatic. A paper-traded strategy is only ever *eligible for human review*.

## 6. Financial categories and break-even capitalization

Kept separate in reports: R&D spend (Claude plan, already paid), infrastructure spend, trading capital, simulated research returns, actual trading P&L (Robinhood, outside this repo), and total operational profitability = actual P&L − infrastructure spend.

Break-even capital = annual infrastructure cost ÷ annual net return. Monthly prices are rough assumptions to verify before any spend.

| Infrastructure | Annual cost | break-even @ 10%/yr | @ 25%/yr | @ 60%/yr | @ 138%/yr | capital for cost ≤10% of profit @60%/yr |
|---|---|---|---|---|---|---|
| A: free (GitHub Actions + existing Claude plan) | $0 | $0 | $0 | $0 | $0 | $0 |
| B: + small cloud VM for persistent paper trading (~$6/mo) | $72 | $720 | $288 | $120 | $52 | $1,200 |
| C: B + intraday market data (~$30/mo) | $432 | $4,320 | $1,728 | $720 | $313 | $7,200 |
| D: C + Claude API for automated analysis (~$50/mo) | $1,032 | $10,320 | $4,128 | $1,720 | $748 | $17,200 |

Current decision: **configuration A**. B and above are justified only after a strategy survives paper trading.

## 7. Runtime limits (GitHub Actions)

Public repos: free standard runners. Private repos on GitHub Free: 2,000 minutes per month, 500 MB of artifacts, 10 GB of cache. A daily cycle is about 5–15 minutes, so roughly 300 minutes a month. Scheduled workflows in a public repo are disabled after 60 days with no repo activity; the daily results commit counts as activity. Some users report that cron schedules don't fire on private repos under GitHub Free (unconfirmed by GitHub's docs); `workflow_dispatch` remains available.

## 8. Migration path

Everything runs as `python -m apex.cli data|cycle`. Moving to a VM means cron (or systemd timers) calling the same commands. JSONL/Parquet can load into Postgres without code changes to the strategies or validation.
