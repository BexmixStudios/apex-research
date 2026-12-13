# Red-team report (2026-12-13)

**Reviewers:** two independent read-only subagents.
1. A **strategy reviewer** (before remediation). It was given the code, not the audit conclusions. It
   checked all 24 registered strategies.
2. An **engine red team** (after engine 2.0.1). It was given the v2 diff and results and told not to
   read the docs. Its brief was to find what is wrong, not to approve.

Neither was rewarded for approvals. Their full findings are summarized below, with dispositions.

## 1. Strategy reviewer: key findings

- **No look-ahead.** Truncation tests at 3 cut dates matched exactly for all 24 strategies, and the gap
  strategies use only the open.
- **Critical:** the SPA gate compared raw returns, which rewards leverage. H018 was rejected solely on
  it, as were H111, H114 (Sharpe 0.92), H115 and H004. → fixed (volatility-matched SPA, AUD-013).
- Sizing by all columns, including pre-inception assets, kept exposure far below 1 → fixed.
- Spec mismatches (H022, H013, H004/H020, H109) → backlog as new versions.
- Wrong benchmarks (H023, H106/b) → re-registered.
- Crypto universe survivorship-biased → flagged.
- Full table: `INDEPENDENT_AUDIT.md`, AUD-017.

## 2. Engine red team: findings and dispositions

| ID | Sev | Finding | Disposition |
|---|---|---|---|
| F1 | high | The hypothesis hash covered only yaml fields. Strategy code changes (v1→v2 sizing, ties, annualization, calendar) were re-run as zero-trial replications. | **Fixed:** code-aware hash (strategy source and helpers, symbols, capital, holdout start). **Retroactive +79 trials** for 28 hypotheses (total 232). |
| F2 | high | Engine 2.0.1 was committed 2 minutes after the first GPT results were seen, giving borderline results an uncounted re-roll. | **Rule adopted before reading 2.0.1 results** (validation standard §7): Tier 2 requires a pass under every engine version run since the results were first seen. 2.0.0 validated nothing, so **nothing can reach Tier 2 in this release**. Engine changes are frozen while results are being reported. |
| F3 | medium | The requeue defaulted to "replication" (no baseline, unknown id, unreadable sha, error-only history). | **Fixed:** count by default; unreadable baseline raises; error-only hypotheses are not replications. |
| F4 | medium | On a long→short flip the flip-day P&L was counted in both trades. | **Fixed** (pre/post-fill split). Regression test. |
| F5 | medium | Trade return used first-bar notional, so scale-ins could inflate a +10% trade to +100%. | **Fixed** (committed capital). Trade statistics from engine ≤ 2.0.1 (profit factor, expectancy, win rate) are **unreliable** and not used by any gate. |
| F6 | medium | Cost stress was reported but never gated. | **Fixed:** gate at ETF 2× and crypto 95 bps per side. |
| F7 | medium | The per-hypothesis benchmark field was unrestricted (e.g. `cash` makes SPA a mean > 0 test). | **Fixed:** SPA must also pass against the asset-class default (SPY/BTC, vol-matched); `cash` needs an explicit flag. |
| F8 | medium | Holdout reopenings were logged but not blocked; GPT hypotheses were designed after the holdout period. | **Fixed:** never reopened (prospective paper only, with owner review); `holdout_class` records "registered after holdout start"; v1 openings backfilled into the ledger. |
| F9 | medium | Crypto next-open ≈ signal close: effectively a same-print fill. | **Fixed:** one-bar fill-delay stress gate (next close). |
| F10 | low-med | Market-on-close could be promoted, and its liquidity used the same day's volume. | **Fixed:** exploratory unless `pre_close_signal`; liquidity always from prior bars. |
| F11 | low-med | PBO `not_applicable` for small grids; sibling hypotheses avoid PBO. | **Backlog:** family-level PBO across siblings. DSR still counts every trial. |
| F12 | low | Open-time tradability needed the close; zero volume blocked exits; retries touched non-pending assets; delisted assets never sellable; crypto volume units. | (a)(b)(c) **fixed**; (d)(f) **backlog**. |
| F13 | low | Production DSR uses the pooled screen-Sharpe variance, which is less conservative than the 1/n calibration proxy; calibration is small. | **Backlog:** calibrate with the production rule; more seeds and null types. |
| F14 | low | Report labels and engine mixing. | **Fixed:** `p_capital_impaired_50_1y` label; engine comparison shows the exact engine version. |

Checked and found sound: look-ahead in all GPT strategies (future-perturbation test), walk-forward
selection and stitching, hand-computed accounting cases (next-open, cost-funded fills, partial fills,
wipe-out), fail-closed handling of NaN and missing benchmarks, volatility-matched SPA (equivalent to a
Sharpe comparison; fixed k ignores its estimation error, which is minor), and trial totals (sum of
`trials_added` equals the state count).

## 3. Red-team verdict on the research results

No result from this engine should be trusted for promotion. None has passed: 0 validated under 2.0.0,
2.0.1 and 2.1.0. The most promising lead, GPT001, rests on a survivorship-biased coin list and a DSR
well below 0.9. Under F2 it can be at most exploratory in this release.
