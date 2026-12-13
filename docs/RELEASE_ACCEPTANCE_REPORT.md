# Release acceptance report: independent audit and alpha expansion v1

Branch `research/independent-alpha-expansion-v1` · engine 2.1.0 · 2026-12-13 · **not merged** (owner decision).
All performance figures are **simulated** walk-forward research results, not trading results.

## A. Executive summary

- **Status:** after a full engine remediation, **no strategy is validated**, none is in paper trading,
  and none is deployment-eligible. 47 hypotheses were re-run or newly run under the corrected engine:
  31 rejected at validation, 15 at the screen, 1 at walk-forward.
- **What changed most:** engine v1 assumed same-close fills, rebalanced constant weights for free,
  skipped transition costs, let missing tests pass, and its benchmark test rewarded leverage while
  rejecting any de-risked strategy. All of that is fixed and covered by tests. The corrected results
  are close to v1 on average (most Sharpe ratios moved by under 0.1). The engine was not flattering the
  research much; it was mis-judging it in specific places (H018, H114, H111 were wrongly rejected by the
  raw-return SPA, and are now rejected only by the DSR).
- **Binding constraint:** the Deflated Sharpe Ratio after 232 counted trials. Five strategies fail
  *only* the DSR: H018, GPT001, H024, H114, H111. Two of them (H018, GPT001) use a survivorship-biased
  coin list, and H024 a survivorship-biased stock list with a −60% drawdown, so none could be promoted
  even with a higher DSR.
- **Most promising lead:** GPT001 (risk-managed crypto momentum). Sharpe 1.35, CAGR 49.7% (≈3.4% a
  month), max drawdown −45.5%. The volatility targeting and cash filter cut H019's −89.5% drawdown in
  half while keeping a higher Sharpe (1.35 vs 1.19 over the same bars). It survives 95 bps per side
  (Sharpe 1.16) and one-bar-late fills (1.11). DSR 0.71, survivorship-biased universe, and by the
  engine-revision rule it can be at most exploratory in this release.
- **Remaining risks:** pseudo-historical holdout; DSR inputs and calibration (red team F13); no measured
  crypto spreads; strategy spec mismatches in the backlog; price data not hashed per file.

## B. Audit disposition (details: `INDEPENDENT_AUDIT.md`, `RED_TEAM_REPORT.md`)

| Finding | Disposition | Status |
|---|---|---|
| AUD-001 timing | Confirmed | Corrected (next-open default; same-print strategies exploratory) |
| AUD-002 next-open attribution | Partially confirmed | Corrected (exact two-segment compounding) |
| AUD-003 turnover/drift | Confirmed | Corrected (self-financing drift accounting) |
| AUD-004 walk-forward transitions | Confirmed | Corrected (stitched path; v1 concat kept as diagnostic) |
| AUD-005 crypto costs | Partially confirmed | Corrected (base 50 bps per side; 25/50/95/150 stress; 95 bps gate); measurement **blocked** |
| AUD-006 drawdown baseline | Confirmed | Corrected |
| AUD-007 bootstrap indexing | Confirmed | Corrected |
| AUD-008 risk of ruin | Confirmed | Corrected (breach / impairment / wipe-out) |
| AUD-009 net trades | Confirmed | Corrected (net, closed, committed capital, flips) |
| AUD-010 annualization | Partially confirmed | Corrected (portfolio module residual documented) |
| AUD-011 fail-open | Confirmed | Corrected (fail closed; PBO not-applicable rule) |
| AUD-012 drawdown gate | Confirmed | Corrected (risk classes A–D; D rejected) |
| AUD-013 inference | Confirmed | Corrected (vol-matched SPA + default-benchmark SPA); iid limits documented |
| AUD-014 holdout | Partially confirmed | Corrected (append-only ledger, never reopened, pseudo class, prospective tier) |
| AUD-015 missing data/liquidity | Confirmed | Corrected |
| AUD-016 calendar | Partially confirmed | Corrected (NYSE sessions) |
| AUD-017 strategies | Confirmed (multiple) | Partly corrected; spec mismatches in backlog as new versions |
| Red team F1–F14 | 14 findings | F1, F3–F10, F12, F14 fixed; F2 by pre-committed rule; F11, F13 backlog |

No audit finding was rejected outright; four were only partly correct as stated.

## C. Engineering results

- Engine 2.1.0. About 27 commits on the branch (`git log 9694c71..HEAD`). Files: `ENGINE_REMEDIATION.md`.
- Tests: **94 passing, 0 failing** (48 original, 31 engine v2, 11 GPT strategies, 4 v1 reproductions).
  CI (GitHub Actions test job) green on every push; three engine research cycles completed on the
  branch (2.0.0, 2.0.1, 2.1.0), all successful.
- Calibration (2.1.0): 0/48 false positives on noise; planted-edge power 0/4, 0/4, 3/4, 4/4.

## D. Research results

| | Count |
|---|---|
| Hypotheses registered | 54 (incl. 10 attributed to ChatGPT, of which GPT002c is blocked; 7 blocked by data in total) |
| Run under engine 2.1.0 | 47 |
| Global trial count | **232** (131 at baseline; +12 GPT; +10 for three re-specified benchmarks; +79 retroactive for code-changed hypotheses) |
| Validated (Tier 2+) | **0** |
| Awaiting data | 7 (H101, H102, H104, H105, H107, H108, GPT002c) |
| Prospective evaluation | 0 |
| Holdout openings | 2 (H018, H024 under v1; none since) |

GPT hypotheses: GPT001 rejected at validation (DSR only); GPT004b rejected (DSR, SPA); GPT002a,
GPT002b, GPT003, GPT004a, GPT005, GPT006, GPT006c rejected at the screen (best research Sharpe
0.38 / −0.01 / 0.38 / 0.38 / 0.29 / 0.20 / 0.21, needs 0.4). GPT006's retention band did not beat
its control (0.20 vs 0.21 screen Sharpe).

## E. Comparative performance (v1 vs corrected engine 2.1.0)

¹ For screen rejections the 2.1.0 Sharpe column shows the research-period screen Sharpe (no
walk-forward was run). "SPA p (raw)" is the v1 definition, for comparison only.

| ID | Attribution | v1 stage | 2.1.0 stage | v1 Sharpe | 2.1.0 Sharpe¹ | v1 CAGR | 2.1.0 CAGR | v1 max DD | 2.1.0 max DD | Risk | DSR | SPA p (vol-matched) | SPA p (raw, v1 def.) | Turnover/yr | Cost drag/yr | Failed tests |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| H018 | claude | rej. validation | rej. validation | 1.45 | 1.41 | 47.0% | 42.1% | -30.6% | -30.4% | B | 0.75 | 0.06 | 1.00 | 4.86 | 2.5% | dsr |
| GPT001 | chatgpt | new | rej. validation | – | 1.35 | – | 49.7% | – | -45.5% | C | 0.71 | 0.05 | 1.00 | 14.60 | 7.4% | dsr |
| H019 | claude | rej. validation | rej. validation | 1.33 | 1.29 | 135.9% | 125.7% | -87.2% | -89.5% | D | 0.65 | 0.14 | 0.03 | 32.29 | 16.8% | dsr, spa, spa_default, bootstrap |
| H020 | claude | rej. validation | rej. validation | 1.08 | 1.07 | 57.5% | 61.3% | -66.1% | -77.0% | D | 0.46 | 0.16 | 0.23 | 8.47 | 4.3% | dsr, spa, spa_default, bootstrap |
| H024 | claude | rej. validation | rej. validation | 1.04 | 1.02 | 28.8% | 28.1% | -58.1% | -59.9% | D | 0.64 | 0.00 | 0.00 | 7.13 | 0.3% | dsr |
| H114 | claude | rej. validation | rej. validation | 0.92 | 0.90 | 8.2% | 7.9% | -22.4% | -22.5% | B | 0.45 | 0.05 | 1.00 | 0.94 | 0.0% | dsr |
| H023 | claude | rej. validation | rej. validation | 0.80 | 0.78 | 28.1% | 26.9% | -50.3% | -49.4% | C | 0.34 | 0.12 | 1.00 | 3.73 | 0.0% | dsr, spa, spa_default |
| H116 | claude | rej. validation | rej. validation | 0.82 | 0.76 | 39.1% | 32.1% | -78.3% | -80.3% | D | 0.21 | 0.37 | 0.35 | 18.23 | 9.1% | dsr, spa, spa_default, bootstrap |
| H001 | claude | rej. validation | rej. validation | 0.76 | 0.75 | 4.4% | 4.3% | -14.6% | -15.6% | A | 0.24 | 0.14 | 1.00 | 2.08 | 0.0% | dsr, spa, spa_default |
| H017 | claude | rej. validation | rej. validation | 0.72 | 0.71 | 5.4% | 5.3% | -17.6% | -18.3% | A | 0.19 | 0.16 | 1.00 | 3.50 | 0.0% | dsr, spa, spa_default |
| H111 | claude | rej. validation | rej. validation | 0.71 | 0.70 | 8.5% | 8.4% | -28.8% | -28.5% | B | 0.17 | 0.03 | 1.00 | 1.62 | 0.0% | dsr |
| H004 | claude | rej. validation | rej. validation | 0.69 | 0.69 | 4.6% | 4.8% | -18.6% | -18.6% | A | 0.17 | 0.21 | 1.00 | 1.93 | 0.0% | dsr, spa, spa_default |
| GPT004b | chatgpt | new | rej. validation | – | 0.68 | – | 7.6% | – | -23.0% | B | 0.16 | 0.18 | 1.00 | 5.14 | 0.1% | dsr, spa, spa_default |
| H010 | claude | rej. validation | rej. validation | 0.68 | 0.67 | 9.8% | 9.8% | -44.1% | -44.7% | C | 0.14 | 0.05 | 0.42 | 3.22 | 0.0% | dsr, pbo |
| H022 | claude | rej. validation | rej. validation | 0.65 | 0.63 | 13.6% | 13.2% | -54.3% | -51.9% | D | 0.11 | 0.28 | 0.10 | 1.67 | 0.0% | dsr, pbo, spa, spa_default |
| H006 | claude | rej. validation | rej. validation | 0.54 | 0.62 | 4.5% | 5.0% | -22.6% | -18.3% | A | 0.10 | 0.39 | 1.00 | 26.83 | 0.3% | dsr, pbo, spa, spa_default |
| H012 | claude | rej. validation | rej. validation | 0.54 | 0.61 | 2.7% | 3.4% | -7.8% | -9.7% | A | 0.10 | 0.36 | 1.00 | 3.49 | 0.0% | dsr, spa, spa_default |
| H103b | claude | rej. validation | rej. validation | 0.60 | 0.61 | 7.2% | 7.3% | -25.9% | -25.9% | B | 0.09 | 0.43 | 1.00 | – | – | dsr, spa, spa_default |
| H112 | claude | rej. validation | rej. validation | 0.67 | 0.61 | 24.7% | 19.7% | -76.1% | -76.1% | D | 0.12 | 1.00 | 1.00 | 4.37 | 2.2% | dsr, spa, spa_default, bootstrap |
| H024-T-us_sectors | claude | rej. validation | rej. validation | 0.53 | 0.52 | 9.2% | 8.9% | -49.1% | -48.4% | C | 0.05 | 1.00 | 0.49 | 6.76 | 0.1% | dsr, spa, spa_default |
| H015 | claude | rej. validation | rej. validation | 0.45 | 0.51 | 8.4% | 10.2% | -60.3% | -60.2% | D | 0.05 | 1.00 | 0.26 | 44.98 | 0.6% | dsr, spa, spa_default, cost_stress |
| H009 | claude | rej. validation | rej. validation | 0.55 | 0.51 | 3.9% | 3.5% | -15.7% | -15.1% | A | 0.04 | 1.00 | 1.00 | 9.86 | 0.1% | dsr, spa, spa_default, cost_stress, fill_delay |
| H021 | claude | rej. validation | rej. validation | 0.52 | 0.50 | 20.4% | 18.8% | -36.4% | -38.1% | C | 0.03 | 1.00 | 1.00 | 9.26 | 4.8% | wf_sharpe, dsr, spa, spa_default, cost_stress, fill_delay, bootstrap |
| H014 | claude | rej. validation | rej. validation | 0.48 | 0.48 | 5.8% | 5.7% | -21.1% | -19.0% | A | 0.04 | 1.00 | 1.00 | 22.15 | 0.3% | wf_sharpe, dsr, spa, spa_default, cost_stress, fill_delay |
| H016 | claude | rej. validation | rej. validation | 0.47 | 0.40 | 8.9% | 7.1% | -54.6% | -57.6% | D | 0.02 | 1.00 | 1.00 | 44.73 | 0.6% | wf_sharpe, dsr, spa, spa_default, cost_stress, fill_delay, bootstrap |
| H003 | claude | rej. validation | rej. validation | 0.40 | 0.40 | 6.4% | 6.4% | -51.2% | -57.2% | D | 0.01 | 1.00 | 1.00 | 11.03 | 0.1% | wf_sharpe, dsr, pbo, spa, spa_default, cost_stress, fill_delay, bootstrap |
| H002 | claude | rej. validation | rej. validation | 0.35 | 0.40 | 4.6% | 5.4% | -44.9% | -43.2% | C | 0.01 | 1.00 | 1.00 | 5.62 | 0.1% | wf_sharpe, dsr, spa, spa_default, cost_stress, fill_delay, bootstrap |
| H113 | claude | rej. validation | rej. validation | 0.33 | 0.34 | 3.0% | 3.1% | -29.1% | -33.0% | B | 0.02 | 1.00 | 1.00 | 15.03 | 0.2% | wf_sharpe, wf_psr, dsr, spa, spa_default, cost_stress, fill_delay, bootstrap |
| H109 | claude | rej. validation | rej. validation | 0.30 | 0.30 | 1.9% | 1.9% | -19.3% | -19.3% | A | 0.00 | 1.00 | 1.00 | – | – | wf_sharpe, dsr, spa, spa_default, bootstrap |
| H007 | claude | rej. validation | rej. validation | 0.55 | 0.29 | 3.5% | 1.7% | -12.6% | -15.5% | A | 0.01 | 1.00 | 1.00 | 18.66 | 0.2% | wf_sharpe, wf_psr, dsr, spa, spa_default, cost_stress, fill_delay, bootstrap |
| H011 | claude | rej. validation | rej. validation | 0.34 | 0.27 | 5.1% | 3.4% | -56.1% | -58.5% | D | 0.00 | 1.00 | 1.00 | 8.80 | 0.1% | wf_sharpe, wf_psr, dsr, pbo, spa, spa_default, cost_stress, fill_delay, bootstrap |
| GPT003 | chatgpt | new | rej. screen | – | 0.38 | – | – | – | – | – | – | – | – | – | – | screen |
| GPT005 | chatgpt | new | rej. screen | – | 0.29 | – | – | – | – | – | – | – | – | – | – | screen |
| GPT006 | chatgpt | new | rej. screen | – | 0.20 | – | – | – | – | – | – | – | – | – | – | screen |
| GPT004a | chatgpt | new | rej. screen | – | 0.38 | – | – | – | – | – | – | – | – | – | – | screen |
| GPT006c | chatgpt | new | rej. screen | – | 0.21 | – | – | – | – | – | – | – | – | – | – | screen |
| H110 | claude | rej. screen | rej. screen | – | 0.39 | – | – | – | – | – | – | – | – | – | – | screen |
| H115 | claude | rej. validation | rej. screen | 0.47 | 0.40 | 5.8% | – | -36.6% | – | – | – | – | – | – | – | screen |
| H008 | claude | rej. screen | rej. screen | – | -0.02 | – | – | – | – | – | – | – | – | – | – | screen |
| H103c | claude | rej. screen | rej. screen | – | -0.16 | – | – | – | – | – | – | – | – | – | – | screen |
| GPT002a | chatgpt | new | rej. screen | – | 0.33 | – | – | – | – | – | – | – | – | – | – | screen |
| GPT002b | chatgpt | new | rej. screen | – | -0.01 | – | – | – | – | – | – | – | – | – | – | screen |
| H005 | claude | rej. screen | rej. screen | – | 0.30 | – | – | – | – | – | – | – | – | – | – | screen |
| H106 | claude | rej. wf | rej. wf | – | 0.68 | – | – | – | – | – | – | – | – | – | – | walk-forward too short |
| H103 | claude | rej. screen | rej. screen | – | 0.21 | – | – | – | – | – | – | – | – | – | – | screen |
| H106b | claude | rej. screen | rej. screen | – | 0.32 | – | – | – | – | – | – | – | – | – | – | screen |
| H013 | claude | rej. screen | rej. screen | – | -0.02 | – | – | – | – | – | – | – | – | – | – | screen |

Engine-by-engine detail: `results/engine_comparison.csv`; leaderboard: `results/leaderboard.csv`.

## F. Capital feasibility

See `SMALL_ACCOUNT_FEASIBILITY.md`. In short: fractional shares make 3-position ETF strategies
placeable down to about $150, but broker-side stops need whole shares. Crypto spreads dominate small
crypto strategies (GPT001 pays about 7% a year at 50 bps per side, 14% at 95). At $150, even the best
*rejected* simulation is worth about $75 a year against a simulated worst drawdown of about $68.

## G. Research outlook (highest-value next experiments)

1. **Survivorship-free crypto universe** (point-in-time top-N by market cap). It would let GPT001/H018
   be tested on an honest universe. GPT001 is the strongest lead and its main defect is the universe.
   Data: free CoinGecko/CoinMarketCap historical rankings, if reachable from the runner (probe first).
2. **Prospective paper record for the DSR-only failures (H018, GPT001, H114, H111)** as an *exploratory*
   forward log (Tier 1, clearly labelled). Forward data is the only evidence that is not penalized by
   the 232 trials.
3. **Corrected re-registrations from the audit backlog** (H022v2 vol filter, H013v2 true lead-lag,
   H004v2/H020v2 price-vs-MA, H113v2 AGG/month-end). They test the stated hypotheses rather than
   variants.
4. **Unblock H101/H107** with an SEC contact email stored as a private Actions secret (owner action).
5. **Measured crypto spreads** to replace the 50/95 bps assumptions.

Every additional trial lowers every DSR, so new hypotheses should be few and well-motivated.

## H. Owner decisions required

| Decision | Recommendation |
|---|---|
| Merge this branch into `main` | Review the PR. The validation standard changes below are material. |
| Adopt the engine v2 validation standard (vol-matched SPA, fail-closed, risk gate at −50%, cost/fill-delay gates, crypto base 50 bps) | Recommended: all of these are stricter or fairer. None was chosen to let a strategy pass. |
| Adopt the provisional Tier 5 deployment profile | Recommended as written (provisional). |
| Crypto spread measurement (periodic private read-only quote sampling) | Needed to replace assumptions; data must stay private. |
| SEC EDGAR contact email as a private Actions secret | Unblocks two hypotheses at no cost. |
| Monthly review scheduled task | Optional. |
| Paid data / infrastructure | **None proposed.** |
| Live deployment | **None proposed. Nothing is eligible.** |

## I. Evidence

- Branch: https://github.com/BexmixStudios/apex-research/tree/research/independent-alpha-expansion-v1
- Pull request: see the PR opened from this branch (not merged).
- Tests: GitHub Actions `research-cycle` → `test` job on the branch; locally `python -m pytest -q tests`.
- Research outputs: `results/REPORT.md`, `results/leaderboard.csv`, `results/engine_comparison.csv`,
  `results/calibration_engine_v2.json`, `results/feasibility.csv`, `results/holdout_ledger.jsonl`,
  `results/baseline/`.
- Private Google Drive (owner only; not linked from this public repo): weekly executive report,
  architecture standard v0.2.0, trading playbook review.
