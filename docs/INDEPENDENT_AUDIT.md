# Independent audit of the APEX research engine (engine v1 → v2)

Date: 2026-12-13 · Baseline: commit `9694c71` (v0.3.0, engine v1), 131 counted trials, 2 holdout openings
(H018, H024), 50 experiment records. The baseline is in `results/baseline/` (manifest with SHA-256 hashes, v1
leaderboard, v1 state, v1 walk-forward streams).

The ChatGPT preliminary audit listed 17 findings (AUD-001 to AUD-017). Each one was checked against the
code before anything changed. "Confirmed" means a test reproduced the defect. Reproductions against a
frozen copy of engine v1 (`apex/legacy_v1.py`) are in `tests/test_audit_v1_repro.py`. Regression tests
for the corrected engine are in `tests/test_engine_v2.py`, `tests/test_engine.py` and
`tests/test_gpt_strategies.py`.

Severity is the effect on research conclusions: **critical** can flip a pass/fail decision; **high**
materially biases reported performance; **medium** biases it in some strategies; **low** is cosmetic or
rare.

## Disposition summary

| ID | Area | Disposition | Severity | Status |
|---|---|---|---|---|
| AUD-001 | Signal vs execution timing | Confirmed | high | Corrected |
| AUD-002 | Next-open return attribution | Partially confirmed | medium | Corrected |
| AUD-003 | Turnover and weight drift | Confirmed | high | Corrected |
| AUD-004 | Walk-forward transitions | Confirmed | medium | Corrected |
| AUD-005 | Crypto execution costs | Partially confirmed | high | Corrected (scenarios); measurement blocked |
| AUD-006 | Drawdown baseline | Confirmed | medium | Corrected |
| AUD-007 | Bootstrap indexing | Confirmed | medium | Corrected |
| AUD-008 | Risk of ruin | Confirmed | medium | Corrected |
| AUD-009 | Net trade profitability | Confirmed | medium | Corrected |
| AUD-010 | Crypto annualization | Partially confirmed | medium | Corrected (portfolio module documented) |
| AUD-011 | Validation fails open | Confirmed | critical | Corrected |
| AUD-012 | No drawdown gate | Confirmed | high | Corrected (risk classes + gate) |
| AUD-013 | Statistical inference / SPA | Confirmed | critical | Corrected (volatility-matched SPA); iid limits documented |
| AUD-014 | Holdout integrity | Partially confirmed | high | Corrected (append-only ledger, pseudo-holdout class, prospective tier) |
| AUD-015 | Missing data and liquidity | Confirmed | medium | Corrected |
| AUD-016 | Calendar strategy timing | Partially confirmed | low | Corrected (NYSE session calendar) |
| AUD-017 | Strategy-specific review | Confirmed (multiple) | high (some) | Partly corrected; rest registered as backlog |

No finding was rejected outright. Five (AUD-002, -005, -010, -014, -016) were only partly right, and those differences are noted below.

## Findings

### AUD-001 Signal and execution timing — confirmed, corrected
- **Where:** `apex/backtest.py::run`, default `fill="close"`; `validation.evaluate` passed `fill="close"`.
- **v1 behavior:** weights computed from the close of day *t* were held from that same close. The test
  `test_aud001_v1_fills_at_signal_close` shows a signal decided at a close capturing the full close→close
  move, including an overnight gap that an order sent after the close could not have caught.
- **v2:** `fill="next_open"` is the default everywhere (research, walk-forward, holdout, paper). The day is
  split into a pre-fill segment (old weights, close→open) and a post-fill segment (new weights,
  open→close). `fill="close"` (market-on-close) is kept only for explicitly pre-close signals and for
  reproducing v1. `fill="next_close"` is also available. Crypto uses Yahoo daily bars with UTC-midnight
  boundaries, so the next open is the first print after the signal bar closes.
- **Gap strategies (H103 family):** they decide at the open of *t* and fill at that same print. Daily data
  cannot model a later fill, so these results are classified `exploratory_same_print`. Validation caps
  them at the new stage `exploratory_only`; they can never reach the holdout or paper trading.
- **Regression:** `test_next_open_fill_excludes_overnight_gap_after_signal`.

### AUD-002 Next-open attribution — partially confirmed, corrected
- v1 used `prev·r_cc + (held − prev)·r_oc` = `prev·r_co + held·r_oc + prev·r_co·r_oc`. The exact value is
  `(1 + prev·r_co)(1 + held·r_oc) − 1`. v1 dropped the cross term `(prev·r_co)(held·r_oc)` and replaced it
  with a per-asset term, and it ignored weight drift. The error is small on normal days but large on
  gap-and-reverse days.
- v2 compounds the two segments exactly, with drifted weights and costs charged between them.
  Regression: `test_large_gap_and_intraday_reversal_exact_compounding` (+20% overnight gap, −25% intraday
  reversal, switching at the open gives exactly +20%).

### AUD-003 Turnover and weight drift — confirmed, corrected
- v1 measured turnover as the change in *target* weights. A constant 50/50 target therefore paid nothing,
  yet was implicitly rebalanced to 50/50 every day (`test_aud003_v1_turnover_ignores_drift`).
- v2 keeps actual holdings that drift with prices (self-financing; cash = 1 − Σweights). It trades only
  when the target changes, when an earlier order was only partly filled or blocked, or (optional
  `drift_band`) when drift exceeds a tolerance. Costs are charged on actual traded notional and paid from
  equity, sized so post-cost weights hit the target. Regressions: `test_two_asset_weight_drift_and_rebalance_turnover`,
  `test_buy_and_hold_equals_asset_return`, `test_flat_prices_lose_exactly_the_costs`.

### AUD-004 Walk-forward transitions — confirmed, corrected
- v1 concatenated each test year's returns from independently simulated parameter streams. A switch
  between parameter sets at a boundary was never traded, so it cost nothing, and positions did not carry
  over.
- v2 selects parameters on train-window returns only, stitches the chosen sets' target weights into one
  chronological path, and simulates that path once, carrying portfolio state across boundaries. The
  first window starts flat and pays its entry. The v1 concatenation is still computed and recorded as
  `legacy_concat_sharpe` for comparison. Regression: `test_walk_forward_charges_parameter_switch_costs`.

### AUD-005 Crypto execution costs — partially confirmed, corrected (scenarios), measurement blocked
- v1 assumed 25 bps per side.
- The playbook records one observation (rule P8, 2026-12-07): Robinhood's BTC/ETH/SOL/XRP bid/ask spread
  was about **1.9% round trip**, i.e. about 95 bps per side. That is one day and one snapshot, not a
  distribution. Robinhood's support page states no markup percentage; it says only that the spread is
  the difference between the estimated buy and sell prices, and its market orders are buffered up to 1%
  (buy) and 5% (sell).
- v2 base case is **50 bps per side** ("intermediate"). Every crypto walk-forward is re-run on the same
  weight path at 25 / 50 / 95 / 150 bps per side (`overfit.cost_stress`). ETFs are stressed at 1×/2×/3×.
- **Blocked:** measured, asset-specific spread distributions need repeated quote snapshots from the
  broker. Those snapshots come from the owner's brokerage session and must stay private. Owner decision
  required (see `RELEASE_ACCEPTANCE_REPORT.md`).

### AUD-006 Drawdown baseline — confirmed, corrected
- v1 started the equity curve after the first return, so a −10% first day showed as a drawdown of about
  0% (`test_aud006_v1_drawdown_misses_first_period_loss`).
- v2 starts every equity curve at initial capital 1.0 (`stats._equity_with_start`) in max drawdown,
  drawdown duration, time under water, bootstrap and risk of ruin. Regression: `test_first_period_loss_counts_in_drawdown`.

### AUD-007 Bootstrap indexing — confirmed, corrected
- v1 generated `max(horizon, n)` indices in `[0, max(horizon, n))` and applied them to a sample of length
  `n`, which raises `IndexError` whenever the horizon is longer than the sample. `paper.degradation` hid a
  related bug by wrapping indices with `% len(x)` after drawing them in the wrong range.
- v2's `stationary_bootstrap_idx(n, block, rng, out_len)` always indexes `[0, n)` for any output length.
  Empty and single-observation inputs return `status: insufficient_data`. Regressions:
  `test_bootstrap_horizons[50|100|300]`, `test_bootstrap_edge_cases`.

### AUD-008 Risk of ruin — confirmed, corrected
- v1 returned NaN for any threshold other than 50%, used 252 bars a year for crypto, did not floor levered
  returns at −100%, and called a 50% peak-to-trough drawdown "ruin".
- v2 `risk_of_ruin(r, years, threshold, leverage, periods)` reports three separate quantities:
  `p_drawdown_breach` (peak-to-trough), `p_capital_impairment` (equity below 1 − threshold of *initial*
  capital) and `p_wipeout` (equity reaches 0). Levered losses are floored at −100% (liquidation). None of
  these is labeled a bankruptcy probability. Regression: `test_risk_of_ruin_thresholds_and_capital_impairment`.

### AUD-009 Net trade profitability — confirmed, corrected
- v1 trade returns summed *gross* weight × return contributions and counted positions still open at the
  end as completed trades.
- v2 trades are same-sign holding spells per asset. Trade P&L is *net* (entry and exit costs, borrow)
  divided by entry notional. Only *closed* trades feed win rate, expectancy and profit factor; open trades
  are counted separately (`meta.open_trades_at_end`). Session strategies' trade returns are net of the
  round-trip cost. Regression: `test_net_closed_trades_include_costs_and_exclude_open_positions`.

### AUD-010 Annualization — partially confirmed, corrected
- `validation.evaluate` already used 365 for crypto metrics. The constant 252 was still hard-coded in
  `strategies._vol` (tsmom, low_vol, inverse_vol), `vol_target_market`, `vol_managed`, borrow costs and
  `risk_of_ruin`. H018's "50%" volatility target was really about 60%, and H112's 0.4/0.6 targets were
  really about 0.48/0.73.
- v2 infers bars per year from the calendar (`backtest.periods_per_year`: 365 when the index contains
  weekends, else 252) everywhere in the engine and the strategies.
- **Remaining:** `portfolio.py` combines strategy streams with mixed calendars at 252. This only affects
  the *exploratory* portfolio study, which is never used for promotion. It is documented, not fixed.

### AUD-011 Validation fails open — confirmed, corrected (critical)
- v1 skipped a mandatory check whenever its value was NaN (PBO for small grids, SPA without a
  benchmark), so a strategy could pass a test that never ran.
- v2 records every test as `pass`, `fail`, `not_applicable`, `insufficient_data`, `not_executed` or
  `error`. Any mandatory test that is not `pass` or an explicitly allowed `not_applicable` rejects the
  strategy. The only `not_applicable` rule is PBO on grids with fewer than 4 configurations, because
  CSCV needs several configurations. For those grids the selection risk is carried by the DSR's global
  trial count. Grids are never enlarged just to make PBO computable. A missing benchmark is now a failure.
  Regression: `test_missing_benchmark_fails_closed_and_small_grid_pbo_not_applicable`. The synthetic
  calibration tests now supply a real benchmark, so they still measure false discoveries instead of
  passing trivially.

### AUD-012 Drawdown gate — confirmed, corrected
- v1 had no drawdown threshold. H019 (−87% walk-forward drawdown) was rejected only by the DSR and the
  bootstrap.
- v2 gives every walk-forward result a **risk class**: A ≥ −20%, B ≥ −35%, C ≥ −50%, D worse. **Class D is
  rejected** (`rejected_risk`) even when every statistical test passes. The stricter deployment-review
  profile (Tier 5) is in `STATISTICAL_VALIDATION_STANDARD.md`. It is set before any new results and is not
  applied retroactively to choose winners.

### AUD-013 Statistical inference — confirmed, corrected (critical)
- **SPA:** v1 ran Hansen's SPA on a *single* column (the selected walk-forward stream) against the
  benchmark, on *raw* return differences. With K = 1 it is a stationary-bootstrap test of mean
  outperformance, not a family-wise test. It also rewarded leverage: 0.5× SPY gave p = 1.00 and 1.5× SPY
  gave p = 0.11. Any de-risked strategy failed by construction. H018 (Sharpe 1.45, DSR 0.91) was rejected
  *only* by this test, and H114 (Sharpe 0.92) likewise.
- v2 tests the excess over a **volatility-matched benchmark** (benchmark scaled to the strategy's realized
  volatility over the same bars), so neither leverage nor de-risking counts as alpha. The raw-return
  p-value is still recorded as `spa_p_raw_return` for continuity. Regression:
  `test_vol_matched_spa_does_not_reward_leverage_or_punish_derisking`. Multiple testing *across*
  hypotheses and parameter sets is handled by the DSR (global trial count), not by SPA. This is documented.
- **Serial dependence:** SPA and the bootstrap use the stationary block bootstrap (dependence-aware). PSR
  and DSR assume iid returns with skew and kurtosis corrections, so they are optimistic when returns are
  autocorrelated. v2 records lag-1 autocorrelation (`overfit.autocorr_lag1`) for review.
- **Correlated trials:** the DSR counts every trial as independent. Correlated trials have a smaller
  effective count, so the deflation is conservative, never optimistic.

### AUD-014 Holdout integrity — partially confirmed, corrected
- v1 logged openings in `state.json`, which was mutable rather than append-only. More importantly, the
  2023+ holdout has been lived through by everyone designing strategies in 2026, so it is a
  *pseudo-holdout* for any hypothesis registered now.
- v2 adds an append-only `results/holdout_ledger.jsonl` (hypothesis version, registration date, frozen
  parameters, engine version, commit SHA, number of previous openings, `unseen` flag,
  `holdout_class: pseudo_historical`). The holdout now warms up on full history, fixing the ML
  classifier's truncated holdout. The decisive test for anything registered after 2026-12-08 is
  **prospective paper trading** (Tier 4). No new historical date is declared unseen.

### AUD-015 Missing data and liquidity — confirmed, corrected
- v1 filled missing returns with 0, so a held asset with no price looked riskless. It also capped
  *positions* by liquidity rather than *trades*.
- v2 marks positions at the last known price while data is missing. An asset with no price at the fill
  cannot be traded that day (counted in `meta.blocked_trades`; a switch into it waits in cash). An asset
  that has never had a price cannot be bought. Each day's traded notional per asset is capped at
  `max_participation × 20-day dollar volume` known before the day. Unknown liquidity allows exits only.
  Unfilled remainders are retried (`meta.partial_fill_days`). Regressions: `test_missing_prices_*`,
  `test_asset_inception_*`, `test_zero_liquidity_*`, `test_no_leverage_and_forced_liquidation`.

### AUD-016 Calendar strategies — partially confirmed, corrected
- H110 and H115 used `pandas.BDay`, which ignores exchange holidays. When a month started on a holiday,
  turn-of-month held only two sessions after the turn. The strategies were causal (calendar only).
- v2 uses a rules-based NYSE session calendar (`apex/calendar.py`): regular holidays, Juneteenth from
  2022, and unscheduled closures from 2001, 2004, 2007, 2012, 2018 and 2025. Early-close half days count as
  full sessions, which daily data cannot distinguish. Regression: `test_turn_of_month_calendar`
  (January 2020 holds Jan 2, 3 and 6).

### AUD-017 Strategy-specific review — confirmed (multiple)
An independent read-only review of all 24 registered strategies found **no look-ahead** (truncation tests
at 3 cut dates for every strategy) but several specification and sizing problems.

| Strategy / hypotheses | Finding | Action |
|---|---|---|
| validation, all | SPA on raw returns (AUD-013) | Corrected |
| tsmom, trend_ma, breakout (H001, H004, H012, H018, H020, H022) | divided by all columns, including pre-inception assets, so exposure stayed far below 1 | Corrected: divide by live assets |
| tsmom/_vol (H018, H112, H010, H114) | √252 for crypto | Corrected |
| _topk (all rankers) | average-rank ties dropped selections | Corrected: `method="first"` |
| trend_ma | no `min_periods`: one NaN price zeroed an asset for `slow` days | Corrected |
| crypto universe (H018–H021, GPT001) | today's surviving coins, not flagged | **Flagged survivorship-biased**: crypto-universe results stop at `validated_wf_biased` |
| H023 | TQQQ claim benchmarked against SPY | Re-registered with TQQQ benchmark (new version, trials counted) |
| H106, H106b | 50/50 BTC/ETH benchmarked against BTC | Re-registered with equal-weight benchmark (new version, trials counted) |
| ml_classifier (H015, H016) | 2-year holdout warm-up shorter than `min_train` | Corrected: holdout runs on full history |
| vol_managed | silent fallback to first column | Corrected: raises |
| H022 | "low-volatility uptrends" but no volatility filter | **Backlog**: register H022v2 |
| H013 | not a lead-lag test (index timing); no IWM | **Backlog**: GPT002 is the corrected cross-asset test; register H013v2 |
| H004, H020 | MA crossover instead of price-vs-MA; H020 trades 10 coins, not BTC/ETH | **Backlog** |
| H109 | "equities" but universe includes bonds and commodities | **Backlog** |
| H017 ensemble | members not normalized by exposure | **Backlog** |
| H113 VAA | TLT instead of AGG; 21-bar instead of month-end rebalancing | **Backlog** |
| H002/H003 | 126 + skip 21 = 5-month formation, not 6 | **Backlog** (documented variant) |
| mean_reversion / rsi2 / vol_squeeze | hard-coded 3/N sizing | Low; backlog |

Backlog items change the hypothesis definition. Under the pre-registration rules they become **new
versions with counted trials**, not silent edits.

## Independent red-team review of engine v2 (2026-12-13)

A separate read-only reviewer was given the v2 code (not this document) and asked to break it. It found
no look-ahead in the engine, the walk-forward or any GPT strategy, and confirmed the accounting on
hand-computed cases. It did find 14 governance and accounting issues, mostly in trial counting and
holdout governance; all of them are in `RED_TEAM_REPORT.md`. The engine 2.1.0 and registry fixes
address F1, F3–F10, F12 and F14. F2 is addressed by a rule committed before the 2.0.1 results were read.
F11 and F13 are in the backlog.

## Calibration after remediation

`scripts/calibration.py` → `results/calibration_engine_v2.json` (the same design as v1, with the
equal-weight universe as the volatility-matched benchmark):

| Test | Engine v1 (docs, 2026-12-08) | 2.0.0 | 2.0.1 | **2.1.0** |
|---|---|---|---|---|
| 48 experiments on pure random walks | 0 validated | 0 | 0 | **0** (20 screen, 5 walk-forward, 23 validation) |
| Planted momentum, strength 0.0 / 0.2 / 0.4 / 0.6 | 0 / 1 / 3 / 4 | 0 / 0 / 4 / 4 | 0 / 0 / 3 / 4 | **0 / 0 / 3 / 4** |

The false-positive rate is unchanged at 0 of 48. The 95% upper bound is about 6%; the calibration covers
8 seeds and 6 strategy families, with no crypto-like or timing-overlay nulls, which is a known limit
(red team F13). Power at the weakest planted edges is slightly lower than in v1, because next-open
fills, full transition costs and the new stress gates remove weak edges that real execution would
erode. That is the intended direction.
