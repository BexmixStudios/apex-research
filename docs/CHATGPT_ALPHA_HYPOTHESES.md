# Independently proposed hypotheses GPT001–GPT006

Source: the ChatGPT preliminary audit (2026-12). Registered on 2026-12-13 in `config/hypotheses.yaml`,
with `attribution: chatgpt`, **before** any test was run. Full pre-registration fields (statement,
rationale, null, data, signal, execution, benchmark, comparators, risk controls, failure conditions,
lineage, planned trials) are in the registry. This file summarizes them. The results are in
`RELEASE_ACCEPTANCE_REPORT.md` and `results/leaderboard.csv`.

Attribution is for traceability, not competition. The same validation standard and engine version apply
to every hypothesis.

| ID | Idea | Universe | Grid (trials) | Gate benchmark (vol-matched) | Diagnostic comparators | Lineage |
|---|---|---|---|---|---|---|
| GPT001 | Risk-managed cross-sectional crypto momentum: 28-day log return / 28-day vol, positive-momentum filter, top 2, ≤ 50% per coin, conservative portfolio vol target 30% or 45%, cash otherwise, weekly | crypto (10 coins, **survivorship-biased**) | target 0.30 / 0.45 (2) | BTC | ETH, equal-weight, H019 stream, H112 stream | H018–H020, H112, H116 |
| GPT002a | Cross-asset residual **convergence**: follower lagging its leader (residual z < −z) catches up over 5 sessions | cross_asset: USO>JETS, TLT>QQQ, UUP>GLD, CPER>XLI, SMH>QQQ | z 1.5 / 2.0 (2) | SPY | – | H013 |
| GPT002b | Cross-asset residual **continuation** (residual z > +z) | same | z 1.5 / 2.0 (2) | SPY | – | H013, GPT002a |
| GPT002c | BTC vs crypto-equity proxy | – | – | – | – | **Blocked**: no proxy with enough history (COIN lists 2021-04); 24/7 vs session hours |
| GPT003 | Beta-adjusted residual momentum: 63-session sum of residuals from a prior-126-session market model, top 3, monthly | us_sectors | 1 | SPY | equal-weight, H003 stream | H108, H003 |
| GPT004a | Breadth **deterioration** overlay: cash when SPY is above its 100-session average but sector breadth fell ≥ 0.25 in 20 sessions | us_sectors (trades SPY) | 1 | SPY | H113, H014 streams | H113, H014 |
| GPT004b | Breadth **improvement** overlay: trend timing plus holding SPY below trend when breadth rose ≥ 0.25 in 20 sessions | us_sectors (trades SPY) | 1 | SPY | – | H113, H014 |
| GPT005 | Downside-volatility-adjusted momentum: 63-session return / max(downside semideviation, 5%), top 3, monthly | us_sectors | 1 | SPY | equal-weight, H003, H010 streams | – |
| GPT006 | Momentum with a retention band (buy top 3, keep while in top 5), weekly | us_sectors | 1 | SPY | GPT006c stream | – |
| GPT006c | Control for GPT006: identical, no retention band | us_sectors | 1 | SPY | – | GPT006 |

Total planned trials: 12 (plus 0 for the blocked GPT002c).

## Design decisions and deviations from the directive

- **Both directions of GPT002 were registered** (a and b), and both are counted. The profitable
  direction is never chosen after the fact.
- **GPT004** was split the same way into the two propositions. Both are overlays on SPY only. Sector-ETF
  breadth is a coarse proxy and is *not* full stock-market breadth.
- **GPT006 control** is a separately registered, counted hypothesis, not a parameter in GPT006's own grid.
  Comparing the two is the hypothesis, not a selection between them. The "calibrated expected-return
  advantage threshold" variant was **not** implemented: it needs a calibration of score units to
  expected return, which would be another estimated model. It is in the backlog.
- **GPT001 volatility estimator**: the conservative choice assumes correlation 1 between selected coins
  (portfolio vol = Σ wᵢσᵢ), which overstates risk and therefore understates exposure. Coin covariance
  over 28 days is too noisy to estimate reliably.
- **GPT001 universe is survivorship-biased** (today's large coins). Even a full pass stops at
  `validated_wf_biased`: no holdout and no paper trading until a point-in-time coin list exists.
- **GPT003** ranks on beta-adjusted residuals but is long-only, so the portfolio is *not* beta-neutral.
- **Benchmarks** listed in the directive beyond the gate benchmark (ETH, equal-weight, H019, H112, raw
  momentum, H113, H014) are computed as diagnostics over the same out-of-sample bars
  (`comparators` in each experiment record). They are not extra gates, which would add hidden selection.
