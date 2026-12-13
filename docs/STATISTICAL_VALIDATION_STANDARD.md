# Statistical validation standard (engine v2.0.0)

Fixed on 2026-12-13, **before** any engine v2 result was seen. These criteria must not be relaxed after
results come in. Any change creates a new standard version and applies only to hypotheses registered
after it.

## 1. Research tiers

| Tier | Name | Requirement | Engine stage(s) |
|---|---|---|---|
| 0 | Registered | Hypothesis, rationale, null, universe, data, signal, execution, grid, benchmark, risk controls, failure conditions and planned trials written down before any test | `registered` |
| 1 | Exploratory | Results exist but have not passed walk-forward validation, or execution cannot be modelled (`exploratory_only`), or the universe is survivorship-biased (`validated_wf_biased`) | `rejected_*`, `exploratory_only`, `validated_wf_biased` |
| 2 | Walk-forward validated | All mandatory tests in §2 pass, risk class A–C | `validated_wf` |
| 3 | Independent validation | Tier 2 plus statistical, execution and red-team reviews recorded (`red_team_status`) and the pseudo-holdout checked | `validated_holdout` + reviews |
| 4 | Prospective paper | Parameters frozen. Collecting genuinely forward observations from the freeze date. Degradation monitored. | `paper_trading` |
| 5 | Deployment-review eligible | Tier 4 plus the deployment profile in §4. **Eligible for human review only. Never automatic. Not an authorization to trade.** | (manual) |

## 2. Mandatory tests (Tier 2), fail closed

Each test result is `pass`, `fail`, `not_applicable`, `insufficient_data`, `not_executed` or `error`.
Anything other than `pass`, or a `not_applicable` listed below, rejects the strategy.

| Test | Criterion | Notes |
|---|---|---|
| Screen | Best research-period Sharpe ≥ 0.4 net; ≥ 20 rebalancing trades | Before walk-forward |
| Walk-forward | ≥ 3 years out-of-sample on a reconstructed position path; Sharpe ≥ 0.5; PSR ≥ 0.90 | 5-year train (3 for crypto), 1-year test |
| DSR | ≥ 0.90 using the **global** trial count and cross-trial Sharpe variance | The count is never reset |
| PBO (CSCV) | ≤ 0.5 | **Not applicable** for grids under 4 configurations; DSR carries the selection risk. Grids are never enlarged to make PBO computable. |
| SPA | p ≤ 0.10 against the **volatility-matched** benchmark | Benchmark scaled to the strategy's realized volatility over the same bars. Raw-return p-value recorded as a diagnostic. |
| Bootstrap | Stationary-bootstrap 5th-percentile CAGR ≥ 0 | Block 20 |
| Risk gate | Walk-forward max drawdown ≥ −50% (classes A–C) | Class D → `rejected_risk` |
| Execution | Fill model executable (not `exploratory_same_print`) | Else `exploratory_only` |
| Universe | Not survivorship-biased | Else `validated_wf_biased` (no holdout, no paper) |

What each test establishes:
- **PSR**: probability that the true Sharpe of *this* return stream exceeds zero, adjusting for skew and
  kurtosis. Assumes iid returns; optimistic under autocorrelation. Lag-1 autocorrelation is recorded.
- **DSR**: PSR against the Sharpe the *best of N skill-less trials* would show. This is the
  multiple-testing control across all hypotheses and parameters. Treating correlated trials as
  independent makes it conservative.
- **PBO**: how often the in-sample best configuration of *this grid* ranks below the out-of-sample
  median. Measures selection within the grid only.
- **SPA (K = 1)**: stationary-bootstrap test that the selected strategy's mean excess over the
  volatility-matched benchmark is positive. It is not a family-wise test in this pipeline; the DSR does
  that job.
- **Bootstrap**: distribution of outcomes under resampled return paths with preserved short-range
  dependence.

## 3. Holdout

The historical holdout starts on 2023-01-01. It is opened once per hypothesis version, and each opening
is appended to `results/holdout_ledger.jsonl`. Everyone designing strategies in 2026 has lived through
2023–2026, so the holdout is classified **pseudo-historical**. Passing it is required for Tier 3 but is
not treated as unseen-data evidence. The unseen-data test is Tier 4 prospective paper trading. Holdout
criteria: Sharpe ≥ 0.3, and not more than 0.3 below the benchmark's Sharpe.

## 4. Deployment-review profile (Tier 5), provisional

Proposed in the audit directive and adopted here as provisional engineering thresholds. They are not
statistical truths. They were set before seeing engine v2 results and are not chosen to fit any existing
strategy.

| Criterion | Threshold | Applicability |
|---|---|---|
| Out-of-sample Sharpe | ≥ 1.0 | Standalone strategies; a portfolio component may qualify through portfolio-level results |
| DSR | ≥ 0.95 | All |
| Max drawdown | ≥ −20% (portfolio level, at the allocated size) | Allocated-capital risk |
| Calmar | ≥ 1.0 | All |
| Net profit factor | ≥ 1.5 | Only where there are ≥ 30 closed trades |
| Cost stress | Sharpe ≥ 0.5 at 2× costs (ETF) or 95 bps per side (crypto); positive at 3× / 150 bps | All |
| Prospective paper | ≥ 90 days, extended until ≥ 30 closed trades or ≥ 12 rebalances | All |
| Defects | No open critical implementation defect | All |
| Reviews | Statistical, execution and red-team approval recorded | All |

**Power note.** With a Sharpe of 1.0, 90 trading days give the annualized Sharpe estimate a standard error of
about 1.7–2.0 (√((1 + SR²/2)/years)). Ninety days of paper trading can catch gross failures (degradation) but cannot
*confirm* an edge. The prospective test is a falsification check, not proof.

## 5. Benchmarks

Default: SPY for ETFs and stocks, BTC for crypto. A hypothesis may pre-register `benchmark`: a symbol,
`equal_weight` (universe buy-and-hold) or `cash`, plus diagnostic `comparators` (symbols,
`equal_weight`, or `stream:<hypothesis id>` for an existing strategy's walk-forward stream). The SPA gate
always uses the volatility-matched benchmark, so a strategy gets no credit for taking more or less market
risk.

## 6. Trial accounting

- Every parameter set tested counts once in the global trial count, which is never reset.
- A **correction-driven replication** under a new engine version uses the same hypothesis version
  (unchanged strategy, universe, grid, session, fill, benchmark, training window). It adds no new trials,
  because no new selection opportunity was created. It is flagged `replication: true`.
- Any change to the definition creates a new hypothesis version whose trials count again (e.g.
  H023/H106/H106b benchmark corrections).
- Choosing between two hypotheses after seeing results (e.g. GPT002a vs GPT002b) is prevented by
  registering both and counting both.

## 7. Engine revisions after results were seen (adopted 2026-12-13, before any 2.0.1 result was read)

An engine revision made after a cycle's results were seen gives every hypothesis another look. Rule:

1. A hypothesis whose results were seen under engine version X and that is then re-run under a revised
   engine Y can be classified Tier 2 or above **only if it passes under every engine version it was run
   under from X onward**. A result that passes only after a revision is reported as
   `exploratory (passed only after engine revision)`, and its re-run trials are counted.
2. Engine 2.0.0 results (2026-12-13 06:37 UTC) were seen before the 2.0.1 fix (warm-up bars counted as
   out-of-sample). Engine 2.0.0 validated nothing. Therefore **no hypothesis can reach Tier 2 in this
   release.** The prospective tier remains the decisive test in any case.
3. Engine changes are frozen once a cycle's results start being reported, until those results are
   written up. Fixes are logged with the list of results already seen.
