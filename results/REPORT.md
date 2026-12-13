# APEX research report (2026-12-13)

_All figures are simulated research results, not trading results._

## Executive summary

- Engine version: 2.0.1 (next-open fills, exact accounting, fail-closed validation, volatility-matched SPA; see docs/)
- Hypotheses registered: 54 (7 blocked by data); tested so far: 47
- Experiments (parameter trials) completed: 153 across 11 cycles
- Rejected: 47 | passed initial screen: 32 | passed out-of-sample validation: 0 | paper trading: 0
- Holdout openings (each counted against us): 2
- Current market regime (rule model): down_hivol

- **Best validated strategy:** none has passed validation yet.
- Best unvalidated walk-forward result (NOT validated): H019 106.3% CAGR (6.22%/month), rejected because: DSR 0.62 < 0.9 after 149 trials; SPA p=0.18: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -12.3% < 0
- **Gap vs 4%/month benchmark:** no validated strategy, so the full 4.00%/month gap remains.
- Exploratory portfolio of ALL walk-forward streams (includes rejected strategies, NOT validated): inverse_vol: 6.1% CAGR, Sharpe 0.86, max DD -17.7%

## This cycle

- GPT003:rejected_screen
- H017:rejected_validation
- GPT005:rejected_screen
- GPT006:rejected_screen
- H018:rejected_validation
- GPT001:rejected_validation
- GPT004a:rejected_screen
- GPT004b:rejected_validation
- GPT006c:rejected_screen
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
- H003:rejected_validation
- H010:rejected_validation
- H012:rejected_validation
- H023:rejected_validation
- H011:rejected_validation
- H022:rejected_validation
- GPT002a:rejected_screen
- GPT002b:rejected_screen
- H020:rejected_validation
- H103c:rejected_screen
- H109:rejected_validation
- H005:rejected_screen
- H009:rejected_validation
- H015:rejected_validation
- H019:rejected_validation
- H106:rejected_wf
- H006:rejected_validation
- H103:rejected_screen
- H103b:rejected_validation
- H007:rejected_validation
- H021:rejected_validation
- H106b:rejected_screen
- H013:rejected_screen
- H016:rejected_validation

Next in queue: 

## Leaderboard (latest experiment per hypothesis)

| id                | family                            | universe       | stage               |   hist_sharpe | oos_cagr   | oos_monthly   | oos_sharpe   | oos_max_dd   | dsr   | pbo   | holdout_sharpe   |   n_trades | why                                                                                                                                                                                    |
|:------------------|:----------------------------------|:---------------|:--------------------|--------------:|:-----------|:--------------|:-------------|:-------------|:------|:------|:-----------------|-----------:|:---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| H018              | crypto_time_series_momentum       | crypto         | rejected_validation |          1.61 | 41.8%      | 2.95%         | 1.40         | -30.3%       | 0.77  | –     | –                |        115 | DSR 0.77 < 0.9 after 149 trials                                                                                                                                                        |
| GPT001            | crypto_risk_managed_xs_momentum   | crypto         | rejected_validation |          1.66 | 49.8%      | 3.42%         | 1.35         | -45.5%       | 0.75  | –     | –                |        203 | DSR 0.75 < 0.9 after 149 trials                                                                                                                                                        |
| H019              | crypto_cross_sectional_momentum   | crypto         | rejected_validation |          1.27 | 106.3%     | 6.22%         | 1.20         | -89.5%       | 0.62  | 0.17  | –                |        226 | DSR 0.62 < 0.9 after 149 trials; SPA p=0.18: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -12.3% < 0                                                         |
| H020              | crypto_trend                      | crypto         | rejected_validation |          1.53 | 64.2%      | 4.22%         | 1.11         | -77.1%       | 0.53  | 0.12  | –                |        216 | DSR 0.53 < 0.9 after 149 trials; SPA p=0.14: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -8.6% < 0                                                          |
| H024              | stock_cross_sectional_momentum    | megacap_stocks | rejected_validation |          0.99 | 28.1%      | 2.09%         | 1.02         | -59.9%       | 0.70  | –     | –                |        290 | DSR 0.70 < 0.9 after 149 trials                                                                                                                                                        |
| H114              | risk_parity                       | global_assets  | rejected_validation |          0.47 | 7.9%       | 0.64%         | 0.90         | -22.5%       | 0.52  | –     | –                |          0 | DSR 0.52 < 0.9 after 149 trials                                                                                                                                                        |
| H023              | leveraged_vol_target              | leveraged      | rejected_validation |          0.89 | 26.9%      | 2.00%         | 0.78         | -49.4%       | 0.38  | –     | –                |          0 | DSR 0.38 < 0.9 after 149 trials; SPA p=0.12: does not beat the volatility-matched benchmark                                                                                            |
| H116              | crypto_dual_momentum              | crypto_perp    | rejected_validation |          1.17 | 32.1%      | 2.35%         | 0.76         | -80.3%       | 0.24  | –     | –                |         64 | DSR 0.24 < 0.9 after 149 trials; SPA p=0.36: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -30.7% < 0                                                         |
| H001              | time_series_momentum              | global_assets  | rejected_validation |          0.77 | 4.3%       | 0.35%         | 0.75         | -15.6%       | 0.29  | 0.21  | –                |        160 | DSR 0.29 < 0.9 after 149 trials; SPA p=0.17: does not beat the volatility-matched benchmark                                                                                            |
| H017              | ensemble                          | global_assets  | rejected_validation |          0.44 | 5.3%       | 0.44%         | 0.71         | -18.3%       | 0.23  | –     | –                |        146 | DSR 0.23 < 0.9 after 149 trials; SPA p=0.16: does not beat the volatility-matched benchmark                                                                                            |
| H111              | volatility_managed                | global_assets  | rejected_validation |          0.48 | 8.4%       | 0.67%         | 0.70         | -28.5%       | 0.21  | –     | –                |          0 | DSR 0.21 < 0.9 after 149 trials                                                                                                                                                        |
| H004              | trend_following                   | global_assets  | rejected_validation |          0.63 | 4.8%       | 0.39%         | 0.69         | -18.6%       | 0.21  | 0.41  | –                |        269 | DSR 0.21 < 0.9 after 149 trials; SPA p=0.21: does not beat the volatility-matched benchmark                                                                                            |
| GPT004b           | breadth_divergence_improvement    | us_sectors     | rejected_validation |          0.54 | 7.6%       | 0.62%         | 0.68         | -23.0%       | 0.20  | –     | –                |         63 | DSR 0.20 < 0.9 after 149 trials; SPA p=0.16: does not beat the volatility-matched benchmark                                                                                            |
| H010              | factor_low_volatility             | us_sectors     | rejected_validation |          0.56 | 9.8%       | 0.78%         | 0.67         | -44.7%       | 0.18  | 0.73  | –                |         93 | DSR 0.18 < 0.9 after 149 trials; PBO 0.73 > 0.5                                                                                                                                        |
| H022              | leveraged_trend                   | leveraged      | rejected_validation |          0.64 | 13.2%      | 1.04%         | 0.63         | -51.9%       | 0.15  | 0.52  | –                |         60 | DSR 0.15 < 0.9 after 149 trials; PBO 0.52 > 0.5; SPA p=0.29: does not beat the volatility-matched benchmark                                                                            |
| H006              | mean_reversion                    | us_sectors     | rejected_validation |          0.76 | 5.0%       | 0.41%         | 0.62         | -18.3%       | 0.14  | 0.85  | –                |       1077 | DSR 0.14 < 0.9 after 153 trials; PBO 0.85 > 0.5; SPA p=0.38: does not beat the volatility-matched benchmark                                                                            |
| H012              | breakout                          | global_assets  | rejected_validation |          0.62 | 3.4%       | 0.28%         | 0.61         | -9.7%        | 0.13  | 0.44  | –                |        347 | DSR 0.13 < 0.9 after 149 trials; SPA p=0.37: does not beat the volatility-matched benchmark                                                                                            |
| H112              | crypto_volatility_managed         | crypto_perp    | rejected_validation |          0.95 | 19.7%      | 1.51%         | 0.61         | -76.1%       | 0.15  | –     | –                |          0 | DSR 0.15 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -23.3% < 0                                                         |
| H103b             | gap_reversal                      | megacap_stocks | rejected_validation |          0.7  | 7.2%       | 0.58%         | 0.60         | -25.9%       | 0.12  | –     | –                |       4801 | DSR 0.12 < 0.9 after 153 trials; SPA p=0.41: does not beat the volatility-matched benchmark                                                                                            |
| H024-T-us_sectors | stock_cross_sectional_momentum    | us_sectors     | rejected_validation |          0.52 | 8.9%       | 0.71%         | 0.52         | -48.4%       | 0.06  | –     | –                |        382 | DSR 0.06 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark                                                                                            |
| H015              | machine_learning_classification   | us_sectors     | rejected_validation |          0.49 | 10.1%      | 0.81%         | 0.51         | -59.9%       | 0.07  | –     | –                |       1165 | DSR 0.07 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark                                                                                            |
| H009              | volatility_compression            | us_sectors     | rejected_validation |          0.43 | 3.5%       | 0.28%         | 0.51         | -15.1%       | 0.06  | 0.09  | –                |        680 | DSR 0.06 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark                                                                                            |
| H021              | crypto_mean_reversion             | crypto         | rejected_validation |          0.48 | 18.7%      | 1.44%         | 0.50         | -38.1%       | 0.04  | 0.03  | –                |         83 | WF Sharpe 0.50 < 0.5; DSR 0.04 < 0.9 after 153 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -12.2% < 0                                   |
| H014              | adaptive_regime                   | us_sectors     | rejected_validation |          0.59 | 5.7%       | 0.46%         | 0.48         | -18.9%       | 0.05  | –     | –                |        587 | WF Sharpe 0.48 < 0.5; DSR 0.05 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark                                                                      |
| H003              | sector_rotation                   | us_sectors     | rejected_validation |          0.43 | 6.4%       | 0.52%         | 0.40         | -57.2%       | 0.02  | 0.55  | –                |        298 | WF Sharpe 0.40 < 0.5; DSR 0.02 < 0.9 after 149 trials; PBO 0.55 > 0.5; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.1% < 0                    |
| H002              | cross_sectional_momentum          | global_assets  | rejected_validation |          0.56 | 5.4%       | 0.44%         | 0.40         | -43.2%       | 0.02  | 0.38  | –                |        200 | WF Sharpe 0.40 < 0.5; DSR 0.02 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.0% < 0                                    |
| H113              | vigilant_asset_allocation         | global_assets  | rejected_validation |          0.79 | 3.1%       | 0.26%         | 0.34         | -33.0%       | 0.02  | –     | –                |        183 | WF Sharpe 0.34 < 0.5; WF PSR 0.89 < 0.9; DSR 0.02 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -2.0% < 0                 |
| H016              | machine_learning_classification   | us_sectors     | rejected_validation |          0.5  | 4.8%       | 0.39%         | 0.31         | -56.2%       | 0.01  | –     | –                |       1669 | WF Sharpe 0.31 < 0.5; WF PSR 0.89 < 0.9; DSR 0.01 < 0.9 after 153 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -4.1% < 0                 |
| H109              | overnight_drift                   | global_assets  | rejected_validation |          0.46 | 1.9%       | 0.16%         | 0.30         | -19.3%       | 0.01  | –     | –                |      48952 | WF Sharpe 0.30 < 0.5; DSR 0.01 < 0.9 after 149 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.1% < 0                                    |
| H007              | mean_reversion                    | global_assets  | rejected_validation |          0.42 | 1.7%       | 0.14%         | 0.30         | -15.5%       | 0.01  | 0.08  | –                |        925 | WF Sharpe 0.30 < 0.5; WF PSR 0.88 < 0.9; DSR 0.01 < 0.9 after 153 trials; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -0.5% < 0                 |
| H011              | dual_momentum                     | global_assets  | rejected_validation |          0.46 | 3.4%       | 0.28%         | 0.27         | -58.5%       | 0.00  | 0.82  | –                |        138 | WF Sharpe 0.27 < 0.5; WF PSR 0.87 < 0.9; DSR 0.00 < 0.9 after 149 trials; PBO 0.82 > 0.5; SPA p=1.00: does not beat the volatility-matched benchmark; bootstrap 5th-pct CAGR -3.9% < 0 |
| H106              | crypto_funding_rates              | crypto_perp    | rejected_wf         |          0.68 | –          | –             | –            | –            | –     | –     | –                |         70 | walk-forward too short (945 days)                                                                                                                                                      |
| H115              | seasonality_halloween             | global_assets  | rejected_screen     |          0.4  | –          | –             | –            | –            | –     | –     | –                |         23 | best research Sharpe 0.40 < 0.4                                                                                                                                                        |
| H110              | turn_of_month                     | global_assets  | rejected_screen     |          0.39 | –          | –             | –            | –            | –     | –     | –                |        823 | best research Sharpe 0.39 < 0.4                                                                                                                                                        |
| GPT004a           | breadth_divergence_deterioration  | us_sectors     | rejected_screen     |          0.38 | –          | –             | –            | –            | –     | –     | –                |         35 | best research Sharpe 0.38 < 0.4                                                                                                                                                        |
| GPT003            | residual_momentum                 | us_sectors     | rejected_screen     |          0.38 | –          | –             | –            | –            | –     | –     | –                |        358 | best research Sharpe 0.38 < 0.4                                                                                                                                                        |
| GPT002a           | cross_asset_residual_convergence  | cross_asset    | rejected_screen     |          0.33 | –          | –             | –            | –            | –     | –     | –                |        618 | best research Sharpe 0.33 < 0.4                                                                                                                                                        |
| H106b             | crypto_funding_rates              | crypto_perp    | rejected_screen     |          0.32 | –          | –             | –            | –            | –     | –     | –                |         28 | best research Sharpe 0.32 < 0.4                                                                                                                                                        |
| H005              | momentum_acceleration             | us_sectors     | rejected_screen     |          0.3  | –          | –             | –            | –            | –     | –     | –                |        387 | best research Sharpe 0.30 < 0.4                                                                                                                                                        |
| GPT005            | downside_volatility_momentum      | us_sectors     | rejected_screen     |          0.29 | –          | –             | –            | –            | –     | –     | –                |        379 | best research Sharpe 0.29 < 0.4                                                                                                                                                        |
| H103              | gap_reversal                      | us_sectors     | rejected_screen     |          0.21 | –          | –             | –            | –            | –     | –     | –                |       1532 | best research Sharpe 0.21 < 0.4                                                                                                                                                        |
| GPT006c           | hysteresis_momentum_control       | us_sectors     | rejected_screen     |          0.21 | –          | –             | –            | –            | –     | –     | –                |        814 | best research Sharpe 0.21 < 0.4                                                                                                                                                        |
| GPT006            | hysteresis_momentum               | us_sectors     | rejected_screen     |          0.2  | –          | –             | –            | –            | –     | –     | –                |        475 | best research Sharpe 0.20 < 0.4                                                                                                                                                        |
| GPT002b           | cross_asset_residual_continuation | cross_asset    | rejected_screen     |         -0.01 | –          | –             | –            | –            | –     | –     | –                |        591 | best research Sharpe -0.01 < 0.4                                                                                                                                                       |
| H008              | pairs_trading                     | us_sectors     | rejected_screen     |         -0.02 | –          | –             | –            | –            | –     | –     | –                |        207 | best research Sharpe -0.02 < 0.4                                                                                                                                                       |
| H013              | cross_asset_lead_lag              | us_sectors     | rejected_screen     |         -0.02 | –          | –             | –            | –            | –     | –     | –                |      18658 | best research Sharpe -0.02 < 0.4                                                                                                                                                       |
| H103c             | gap_continuation                  | megacap_stocks | rejected_screen     |         -0.16 | –          | –             | –            | –            | –     | –     | –                |       1821 | best research Sharpe -0.16 < 0.4                                                                                                                                                       |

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
  "vol_separation": 0.3263639287981402,
  "ret_separation": 0.011869386712486347,
  "counts": {
   "down_hivol": 1271,
   "down_lovol": 361,
   "up_hivol": 1145,
   "up_lovol": 3710
  }
 },
 "challenger_mixture": {
  "vol_separation": 0.21561704430185552,
  "ret_separation": 0.0142816193792915,
  "counts": {
   "calm": 3769,
   "normal": 1493,
   "stressed": 723
  }
 },
 "current": "down_hivol"
}
```