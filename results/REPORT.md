# APEX research report (2026-12-13)

_All figures are simulated research results, not trading results._

## Executive summary

- Engine version: 2.0.0 (next-open fills, exact accounting, fail-closed validation, volatility-matched SPA; see docs/)
- Hypotheses registered: 54 (7 blocked by data); tested so far: 47
- Experiments (parameter trials) completed: 149 across 10 cycles
- Rejected: 46 | passed initial screen: 31 | passed out-of-sample validation: 0 | paper trading: 0
- Holdout openings (each counted against us): 2
- Current market regime (rule model): down_hivol

- **Best validated strategy:** none has passed validation yet.
- Best unvalidated walk-forward result (NOT validated): H019 115.6% CAGR (6.61%/month), rejected because: DSR 0.66 < 0.9 after 145 trials; SPA p=0.18: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -11.4% < 0
- **Gap vs 4%/month benchmark:** no validated strategy, so the full 4.00%/month gap remains.
- Exploratory portfolio of ALL walk-forward streams (includes rejected strategies, NOT validated): equal: 9.2% CAGR, Sharpe 0.90, max DD -24.1%

## This cycle

- GPT003:rejected_screen
- GPT005:rejected_screen
- GPT006:rejected_screen
- H017:rejected_validation
- GPT001:rejected_validation
- GPT004a:rejected_screen
- GPT004b:rejected_validation
- GPT006c:rejected_screen
- H018:rejected_validation
- H110:rejected_screen
- H001:rejected_validation
- H014:rejected_validation
- H024:rejected_validation
- H111:rejected_validation
- H112:rejected_validation
- H113:rejected_validation
- H114:rejected_validation
- H116:rejected_validation
- H024-T-us_sectors:rejected_validation
- H002:rejected_validation
- H004:rejected_validation
- H115:rejected_screen
- H008:rejected_screen
- GPT002a:rejected_screen
- GPT002b:rejected_screen
- H003:rejected_validation
- H010:rejected_validation
- H012:rejected_validation
- H011:rejected_validation
- H022:rejected_validation
- H023:rejected_validation
- H103c:rejected_screen
- H109:rejected_validation
- H015:rejected_validation
- H006:rejected_validation
- H020:rejected_validation
- H005:rejected_screen
- H009:rejected_validation
- H103:rejected_screen
- H103b:rejected_validation
- H007:rejected_validation
- H019:rejected_validation
- H021:rejected_validation
- H106b:rejected_screen
- H013:rejected_screen
- H016:rejected_validation

Next in queue: H106

## Leaderboard (latest experiment per hypothesis)

| id                | family                            | universe       | stage               |   hist_sharpe | oos_cagr   | oos_monthly   | oos_sharpe   | oos_max_dd   | dsr   | pbo   | holdout_sharpe   |   n_trades | why                                                                                                                                                                                    |
|:------------------|:----------------------------------|:---------------|:--------------------|--------------:|:-----------|:--------------|:-------------|:-------------|:------|:------|:-----------------|-----------:|:---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| H018              | crypto_time_series_momentum       | crypto         | rejected_validation |          1.61 | 45.7%      | 3.18%         | 1.52         | -29.4%       | 0.87  | –     | –                |        115 | DSR 0.87 < 0.9 after 139 trials                                                                                                                                                        |
| GPT001            | crypto_risk_managed_xs_momentum   | crypto         | rejected_validation |          1.66 | 52.0%      | 3.55%         | 1.40         | -45.5%       | 0.84  | –     | –                |        203 | DSR 0.84 < 0.9 after 136 trials                                                                                                                                                        |
| H019              | crypto_cross_sectional_momentum   | crypto         | rejected_validation |          1.27 | 115.6%     | 6.61%         | 1.23         | -91.7%       | 0.66  | 0.16  | –                |        226 | DSR 0.66 < 0.9 after 145 trials; SPA p=0.18: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -11.4% < 0                                                         |
| H020              | crypto_trend                      | crypto         | rejected_validation |          1.53 | 72.5%      | 4.65%         | 1.19         | -79.2%       | 0.61  | 0.22  | –                |        216 | DSR 0.61 < 0.9 after 145 trials; SPA p=0.20: does not beat the volatility-matched benchmark                                                                                            |
| H024              | stock_cross_sectional_momentum    | megacap_stocks | rejected_validation |          0.99 | 26.9%      | 2.01%         | 0.98         | -59.9%       | 0.70  | –     | –                |        290 | DSR 0.70 < 0.9 after 139 trials                                                                                                                                                        |
| H114              | risk_parity                       | global_assets  | rejected_validation |          0.47 | 8.0%       | 0.64%         | 0.91         | -22.5%       | 0.58  | –     | –                |          0 | DSR 0.58 < 0.9 after 139 trials                                                                                                                                                        |
| H116              | crypto_dual_momentum              | crypto_perp    | rejected_validation |          1.17 | 46.8%      | 3.25%         | 0.90         | -79.6%       | 0.38  | –     | –                |         64 | DSR 0.38 < 0.9 after 139 trials; SPA p=0.43: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -21.3% < 0                                                         |
| H023              | leveraged_vol_target              | leveraged      | rejected_validation |          0.89 | 21.6%      | 1.65%         | 0.78         | -42.7%       | 0.34  | –     | –                |          0 | DSR 0.34 < 0.9 after 145 trials                                                                                                                                                        |
| H017              | ensemble                          | global_assets  | rejected_validation |          0.44 | 5.2%       | 0.42%         | 0.69         | -18.3%       | 0.29  | –     | –                |        146 | DSR 0.29 < 0.9 after 134 trials; SPA p=0.16: does not beat the volatility-matched benchmark                                                                                            |
| H010              | factor_low_volatility             | us_sectors     | rejected_validation |          0.56 | 10.0%      | 0.80%         | 0.69         | -42.4%       | 0.21  | 0.70  | –                |         93 | DSR 0.21 < 0.9 after 143 trials; PBO 0.70 > 0.5                                                                                                                                        |
| H006              | mean_reversion                    | us_sectors     | rejected_validation |          0.76 | 5.0%       | 0.40%         | 0.68         | -14.9%       | 0.20  | 0.87  | –                |       1077 | DSR 0.20 < 0.9 after 145 trials; PBO 0.87 > 0.5; SPA p=0.20: does not beat the volatility-matched benchmark                                                                            |
| H113              | vigilant_asset_allocation         | global_assets  | rejected_validation |          0.79 | 6.5%       | 0.53%         | 0.66         | -18.7%       | 0.21  | –     | –                |        183 | DSR 0.21 < 0.9 after 139 trials; SPA p=0.27: does not beat the volatility-matched benchmark                                                                                            |
| H103b             | gap_reversal                      | megacap_stocks | rejected_validation |          0.7  | 8.0%       | 0.64%         | 0.66         | -25.9%       | 0.17  | –     | –                |       4802 | DSR 0.17 < 0.9 after 145 trials; SPA p=0.29: does not beat the volatility-matched benchmark                                                                                            |
| GPT004b           | breadth_divergence_improvement    | us_sectors     | rejected_validation |          0.53 | 7.2%       | 0.58%         | 0.65         | -23.0%       | 0.19  | –     | –                |         64 | DSR 0.19 < 0.9 after 138 trials; SPA p=0.19: does not beat the volatility-matched benchmark                                                                                            |
| H001              | time_series_momentum              | global_assets  | rejected_validation |          0.77 | 3.7%       | 0.30%         | 0.65         | -15.6%       | 0.19  | 0.19  | –                |        160 | DSR 0.19 < 0.9 after 139 trials; SPA p=0.27: does not beat the volatility-matched benchmark                                                                                            |
| H004              | trend_following                   | global_assets  | rejected_validation |          0.63 | 4.4%       | 0.36%         | 0.65         | -18.8%       | 0.19  | 0.49  | –                |        269 | DSR 0.19 < 0.9 after 139 trials; SPA p=0.23: does not beat the volatility-matched benchmark                                                                                            |
| H111              | volatility_managed                | global_assets  | rejected_validation |          0.48 | 7.9%       | 0.63%         | 0.64         | -33.0%       | 0.18  | –     | –                |          0 | DSR 0.18 < 0.9 after 139 trials                                                                                                                                                        |
| H112              | crypto_volatility_managed         | crypto_perp    | rejected_validation |          0.95 | 21.6%      | 1.65%         | 0.64         | -76.1%       | 0.18  | –     | –                |          0 | DSR 0.18 < 0.9 after 139 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -23.4% < 0                                                         |
| H012              | breakout                          | global_assets  | rejected_validation |          0.62 | 3.2%       | 0.27%         | 0.62         | -8.0%        | 0.13  | 0.44  | –                |        347 | DSR 0.13 < 0.9 after 143 trials; SPA p=0.31: does not beat the volatility-matched benchmark                                                                                            |
| H022              | leveraged_trend                   | leveraged      | rejected_validation |          0.64 | 10.4%      | 0.83%         | 0.54         | -48.5%       | 0.08  | 0.40  | –                |         60 | DSR 0.08 < 0.9 after 143 trials; SPA p=0.47: does not beat the volatility-matched benchmark                                                                                            |
| H024-T-us_sectors | stock_cross_sectional_momentum    | us_sectors     | rejected_validation |          0.52 | 9.0%       | 0.72%         | 0.53         | -50.9%       | 0.08  | –     | –                |        382 | DSR 0.08 < 0.9 after 139 trials; SPA p=0.49: does not beat the volatility-matched benchmark                                                                                            |
| H009              | volatility_compression            | us_sectors     | rejected_validation |          0.43 | 3.3%       | 0.27%         | 0.49         | -17.6%       | 0.05  | 0.27  | –                |        680 | WF Sharpe 0.49 < 0.5; DSR 0.05 < 0.9 after 145 trials; SPA p=1.00: does not beat the volatility-matched benchmark                                                                      |
| H014              | adaptive_regime                   | us_sectors     | rejected_validation |          0.59 | 5.7%       | 0.46%         | 0.48         | -19.5%       | 0.06  | –     | –                |        587 | WF Sharpe 0.48 < 0.5; DSR 0.06 < 0.9 after 139 trials; SPA p=1.00: does not beat the volatility-matched benchmark                                                                      |
| H003              | sector_rotation                   | us_sectors     | rejected_validation |          0.43 | 7.7%       | 0.62%         | 0.46         | -50.2%       | 0.04  | 0.53  | –                |        298 | WF Sharpe 0.46 < 0.5; DSR 0.04 < 0.9 after 143 trials; PBO 0.53 > 0.5; SPA p=1.00: does not beat the volatility-matched benchmark                                                      |
| H015              | machine_learning_classification   | us_sectors     | rejected_validation |          0.49 | 8.1%       | 0.65%         | 0.45         | -62.6%       | 0.03  | –     | –                |       1164 | WF Sharpe 0.45 < 0.5; DSR 0.03 < 0.9 after 145 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.5% < 0                                    |
| H021              | crypto_mean_reversion             | crypto         | rejected_validation |          0.48 | 13.2%      | 1.04%         | 0.42         | -58.8%       | 0.02  | 0.06  | –                |         83 | WF Sharpe 0.42 < 0.5; DSR 0.02 < 0.9 after 145 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -14.0% < 0                                   |
| H016              | machine_learning_classification   | us_sectors     | rejected_validation |          0.44 | 7.3%       | 0.59%         | 0.42         | -56.4%       | 0.02  | –     | –                |       1629 | WF Sharpe 0.42 < 0.5; DSR 0.02 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -1.6% < 0                                    |
| H002              | cross_sectional_momentum          | global_assets  | rejected_validation |          0.56 | 5.1%       | 0.41%         | 0.38         | -45.4%       | 0.02  | 0.27  | –                |        200 | WF Sharpe 0.38 < 0.5; DSR 0.02 < 0.9 after 139 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -2.0% < 0                                    |
| H007              | mean_reversion                    | global_assets  | rejected_validation |          0.42 | 2.0%       | 0.16%         | 0.33         | -15.5%       | 0.01  | 0.18  | –                |        925 | WF Sharpe 0.33 < 0.5; DSR 0.01 < 0.9 after 145 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.4% < 0                                    |
| H109              | overnight_drift                   | global_assets  | rejected_validation |          0.46 | 1.9%       | 0.16%         | 0.31         | -19.3%       | 0.01  | –     | –                |      48952 | WF Sharpe 0.31 < 0.5; DSR 0.01 < 0.9 after 145 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.3% < 0                                    |
| H011              | dual_momentum                     | global_assets  | rejected_validation |          0.46 | 2.9%       | 0.24%         | 0.24         | -65.4%       | 0.00  | 0.79  | –                |        138 | WF Sharpe 0.24 < 0.5; WF PSR 0.85 < 0.9; DSR 0.00 < 0.9 after 143 trials; PBO 0.79 > 0.5; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -5.7% < 0 |
| H106              | crypto_funding_rates              | crypto_perp    | rejected_wf         |          0.75 | –          | –             | –            | –            | –     | –     | –                |         72 | walk-forward too short (946 days)                                                                                                                                                      |
| H115              | seasonality_halloween             | global_assets  | rejected_screen     |          0.4  | –          | –             | –            | –            | –     | –     | –                |         23 | best research Sharpe 0.40 < 0.4                                                                                                                                                        |
| H110              | turn_of_month                     | global_assets  | rejected_screen     |          0.39 | –          | –             | –            | –            | –     | –     | –                |        823 | best research Sharpe 0.39 < 0.4                                                                                                                                                        |
| GPT004a           | breadth_divergence_deterioration  | us_sectors     | rejected_screen     |          0.39 | –          | –             | –            | –            | –     | –     | –                |         34 | best research Sharpe 0.39 < 0.4                                                                                                                                                        |
| GPT003            | residual_momentum                 | us_sectors     | rejected_screen     |          0.38 | –          | –             | –            | –            | –     | –     | –                |        358 | best research Sharpe 0.38 < 0.4                                                                                                                                                        |
| GPT002a           | cross_asset_residual_convergence  | cross_asset    | rejected_screen     |          0.33 | –          | –             | –            | –            | –     | –     | –                |        618 | best research Sharpe 0.33 < 0.4                                                                                                                                                        |
| H106b             | crypto_funding_rates              | crypto_perp    | rejected_screen     |          0.32 | –          | –             | –            | –            | –     | –     | –                |         28 | best research Sharpe 0.32 < 0.4                                                                                                                                                        |
| H005              | momentum_acceleration             | us_sectors     | rejected_screen     |          0.3  | –          | –             | –            | –            | –     | –     | –                |        387 | best research Sharpe 0.30 < 0.4                                                                                                                                                        |
| GPT005            | downside_volatility_momentum      | us_sectors     | rejected_screen     |          0.29 | –          | –             | –            | –            | –     | –     | –                |        379 | best research Sharpe 0.29 < 0.4                                                                                                                                                        |
| GPT006c           | hysteresis_momentum_control       | us_sectors     | rejected_screen     |          0.21 | –          | –             | –            | –            | –     | –     | –                |        814 | best research Sharpe 0.21 < 0.4                                                                                                                                                        |
| H103              | gap_reversal                      | us_sectors     | rejected_screen     |          0.2  | –          | –             | –            | –            | –     | –     | –                |       1532 | best research Sharpe 0.20 < 0.4                                                                                                                                                        |
| GPT006            | hysteresis_momentum               | us_sectors     | rejected_screen     |          0.2  | –          | –             | –            | –            | –     | –     | –                |        475 | best research Sharpe 0.20 < 0.4                                                                                                                                                        |
| GPT002b           | cross_asset_residual_continuation | cross_asset    | rejected_screen     |         -0.01 | –          | –             | –            | –            | –     | –     | –                |        591 | best research Sharpe -0.01 < 0.4                                                                                                                                                       |
| H008              | pairs_trading                     | us_sectors     | rejected_screen     |         -0.02 | –          | –             | –            | –            | –     | –     | –                |        207 | best research Sharpe -0.02 < 0.4                                                                                                                                                       |
| H013              | cross_asset_lead_lag              | us_sectors     | rejected_screen     |         -0.02 | –          | –             | –            | –            | –     | –     | –                |      18658 | best research Sharpe -0.02 < 0.4                                                                                                                                                       |
| H103c             | gap_continuation                  | megacap_stocks | rejected_screen     |         -0.16 | –          | –             | –            | –            | –     | –     | –                |       1822 | best research Sharpe -0.16 < 0.4                                                                                                                                                       |

## Research bottlenecks (blocked hypotheses)

- H105 market_microstructure: needs level-2 data; also unexploitable at retail latency
- H108 statistical_arbitrage_factor_residuals: needs survivorship-free 300+ stock universe
- H101 post_earnings_drift: SEC EDGAR requires a real contact email in every request; that cannot go in a public repo (would need a private Actions secret)
- H107 index_rebalancing: needs announcement/effective dates (same SEC/contact-email constraint or a paid source)
- H102 opening_range: accumulating 5-min bars since 2026-12-08 (Yahoo serves only 60 days); testable after ~2 years of archive
- H104 intraday_seasonality: accumulating 5-min bars since 2026-12-08; testable after ~2 years of archive
- GPT002c crypto_equity_divergence: no crypto-equity proxy with enough history for 5-year walk-forward plus a 2023+ holdout (COIN lists 2021-04); also BTC trades 24/7 vs equity sessions

## Regime model (champion vs challenger)

```
{
 "production": "rule",
 "rule": {
  "vol_separation": 0.32636363531753965,
  "ret_separation": 0.01186940011477823,
  "counts": {
   "down_hivol": 1271,
   "down_lovol": 361,
   "up_hivol": 1145,
   "up_lovol": 3710
  }
 },
 "challenger_mixture": {
  "vol_separation": 0.215616658120519,
  "ret_separation": 0.014281656180120984,
  "counts": {
   "calm": 3769,
   "normal": 1493,
   "stressed": 723
  }
 },
 "current": "down_hivol"
}
```