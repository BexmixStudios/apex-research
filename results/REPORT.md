# APEX research report (2026-12-13)

_All figures are simulated research results, not trading results._

## Executive summary

- Hypotheses registered: 44 (6 blocked by data); tested so far: 38
- Experiments (parameter trials) completed: 131 across 8 cycles
- Rejected: 38 | passed initial screen: 31 | passed out-of-sample validation: 0 | paper trading: 0
- Holdout openings (each counted against us): 2
- Current market regime (rule model): down_hivol

- **Best validated strategy:** none has passed validation yet.
- Best unvalidated walk-forward result (NOT validated): H019 135.9% CAGR (7.41%/month), rejected because: DSR 0.83 < 0.9 after 98 trials; bootstrap 5th-pct CAGR -3.7% < 0
- **Gap vs 4%/month benchmark:** no validated strategy, so the full 4.00%/month gap remains.
- Exploratory portfolio of ALL walk-forward streams (includes rejected strategies, NOT validated): inverse_vol: 6.1% CAGR, Sharpe 0.87, max DD -17.4%

## This cycle

- H110:rejected_screen
- H111:rejected_validation
- H112:rejected_validation
- H113:rejected_validation
- H114:rejected_validation
- H116:rejected_validation
- H115:rejected_validation

Next in queue: 

## Leaderboard (latest experiment per hypothesis)

| id                | family                          | universe       | stage               |   hist_sharpe | oos_cagr   | oos_monthly   | oos_sharpe   | oos_max_dd   | dsr   | pbo   | holdout_sharpe   |   n_trades | why                                                                                                                                             |
|:------------------|:--------------------------------|:---------------|:--------------------|--------------:|:-----------|:--------------|:-------------|:-------------|:------|:------|:-----------------|-----------:|:------------------------------------------------------------------------------------------------------------------------------------------------|
| H018              | crypto_time_series_momentum     | crypto         | rejected_validation |          1.52 | 47.0%      | 3.26%         | 1.45         | -30.6%       | 0.91  | –     | –                |        120 | SPA p=1.00: does not beat benchmark                                                                                                             |
| H019              | crypto_cross_sectional_momentum | crypto         | rejected_validation |          1.33 | 135.9%     | 7.41%         | 1.33         | -87.2%       | 0.83  | 0.10  | –                |        237 | DSR 0.83 < 0.9 after 98 trials; bootstrap 5th-pct CAGR -3.7% < 0                                                                                |
| H020              | crypto_trend                    | crypto         | rejected_validation |          1.28 | 57.5%      | 3.86%         | 1.08         | -66.1%       | 0.65  | 0.25  | –                |        219 | DSR 0.65 < 0.9 after 94 trials; SPA p=0.29: does not beat benchmark; bootstrap 5th-pct CAGR -8.2% < 0                                           |
| H024              | stock_cross_sectional_momentum  | megacap_stocks | rejected_validation |          1.01 | 28.8%      | 2.13%         | 1.04         | -58.1%       | 0.88  | –     | –                |        295 | DSR 0.88 < 0.9 after 86 trials                                                                                                                  |
| H114              | risk_parity                     | global_assets  | rejected_validation |          0.49 | 8.2%       | 0.66%         | 0.92         | -22.4%       | 0.65  | –     | –                |          3 | DSR 0.65 < 0.9 after 128 trials; SPA p=1.00: does not beat benchmark                                                                            |
| H116              | crypto_dual_momentum            | crypto_perp    | rejected_validation |          1.23 | 39.1%      | 2.79%         | 0.82         | -78.3%       | 0.35  | –     | –                |         64 | DSR 0.35 < 0.9 after 130 trials; SPA p=0.29: does not beat benchmark; bootstrap 5th-pct CAGR -20.3% < 0                                         |
| H023              | leveraged_vol_target            | leveraged      | rejected_validation |          0.91 | 28.1%      | 2.09%         | 0.80         | -50.3%       | 0.56  | –     | –                |          1 | DSR 0.56 < 0.9 after 90 trials                                                                                                                  |
| H001              | time_series_momentum            | global_assets  | rejected_validation |          0.79 | 4.4%       | 0.36%         | 0.76         | -14.6%       | 0.95  | 0.13  | –                |        165 | SPA p=1.00: does not beat benchmark                                                                                                             |
| H017              | ensemble                        | global_assets  | rejected_validation |          0.46 | 5.4%       | 0.44%         | 0.72         | -17.6%       | 1.00  | –     | –                |        156 | SPA p=1.00: does not beat benchmark                                                                                                             |
| H111              | volatility_managed              | global_assets  | rejected_validation |          0.49 | 8.5%       | 0.69%         | 0.71         | -28.8%       | 0.30  | –     | –                |          1 | DSR 0.30 < 0.9 after 122 trials; SPA p=1.00: does not beat benchmark                                                                            |
| H004              | trend_following                 | global_assets  | rejected_validation |          0.68 | 4.6%       | 0.38%         | 0.69         | -18.6%       | 0.75  | 0.63  | –                |        344 | DSR 0.75 < 0.9 after 22 trials; PBO 0.63 > 0.5; SPA p=1.00: does not beat benchmark                                                             |
| H010              | factor_low_volatility           | us_sectors     | rejected_validation |          0.56 | 9.8%       | 0.78%         | 0.68         | -44.1%       | 0.59  | 0.81  | –                |         98 | DSR 0.59 < 0.9 after 45 trials; PBO 0.81 > 0.5; SPA p=0.43: does not beat benchmark                                                             |
| H112              | crypto_volatility_managed       | crypto_perp    | rejected_validation |          0.94 | 24.7%      | 1.85%         | 0.67         | -76.1%       | 0.23  | –     | –                |          1 | DSR 0.23 < 0.9 after 124 trials; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -21.1% < 0                                         |
| H022              | leveraged_trend                 | leveraged      | rejected_validation |          0.64 | 13.6%      | 1.07%         | 0.65         | -54.3%       | 0.55  | 0.88  | –                |         84 | DSR 0.55 < 0.9 after 63 trials; PBO 0.88 > 0.5; SPA p=0.11: does not beat benchmark                                                             |
| H103b             | gap_reversal                    | megacap_stocks | rejected_validation |          0.7  | 7.2%       | 0.58%         | 0.60         | -25.9%       | 0.19  | –     | –                |       4801 | DSR 0.19 < 0.9 after 106 trials; SPA p=1.00: does not beat benchmark                                                                            |
| H007              | mean_reversion                  | global_assets  | rejected_validation |          0.54 | 3.5%       | 0.29%         | 0.55         | -12.6%       | 0.40  | 0.05  | –                |        925 | DSR 0.40 < 0.9 after 41 trials; SPA p=1.00: does not beat benchmark                                                                             |
| H009              | volatility_compression          | us_sectors     | rejected_validation |          0.48 | 3.9%       | 0.32%         | 0.55         | -15.7%       | 0.37  | 0.01  | –                |        467 | DSR 0.37 < 0.9 after 71 trials; SPA p=1.00: does not beat benchmark                                                                             |
| H006              | mean_reversion                  | us_sectors     | rejected_validation |          0.74 | 4.5%       | 0.37%         | 0.54         | -22.6%       | 0.57  | 0.75  | –                |       1078 | DSR 0.57 < 0.9 after 27 trials; PBO 0.75 > 0.5; SPA p=1.00: does not beat benchmark                                                             |
| H012              | breakout                        | global_assets  | rejected_validation |          0.68 | 2.7%       | 0.22%         | 0.54         | -7.8%        | 0.39  | 0.60  | –                |        350 | DSR 0.39 < 0.9 after 49 trials; PBO 0.60 > 0.5; SPA p=1.00: does not beat benchmark                                                             |
| H024-T-us_sectors | stock_cross_sectional_momentum  | us_sectors     | rejected_validation |          0.53 | 9.2%       | 0.73%         | 0.53         | -49.1%       | 0.17  | –     | –                |        387 | DSR 0.17 < 0.9 after 88 trials; SPA p=0.44: does not beat benchmark                                                                             |
| H021              | crypto_mean_reversion           | crypto         | rejected_validation |          0.5  | 20.4%      | 1.56%         | 0.52         | -36.4%       | 0.09  | 0.10  | –                |         84 | DSR 0.09 < 0.9 after 102 trials; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -6.6% < 0                                          |
| H014              | adaptive_regime                 | us_sectors     | rejected_validation |          0.58 | 5.8%       | 0.47%         | 0.48         | -21.1%       | 0.64  | –     | –                |        587 | WF Sharpe 0.48 < 0.5; DSR 0.64 < 0.9 after 10 trials; SPA p=1.00: does not beat benchmark                                                       |
| H115              | seasonality_halloween           | global_assets  | rejected_validation |          0.4  | 5.8%       | 0.47%         | 0.47         | -36.6%       | 0.07  | –     | –                |         24 | WF Sharpe 0.47 < 0.5; DSR 0.07 < 0.9 after 131 trials; SPA p=1.00: does not beat benchmark                                                      |
| H016              | machine_learning_classification | us_sectors     | rejected_validation |          0.55 | 8.9%       | 0.71%         | 0.47         | -54.6%       | 0.24  | –     | –                |       1637 | WF Sharpe 0.47 < 0.5; DSR 0.24 < 0.9 after 77 trials; SPA p=0.41: does not beat benchmark; bootstrap 5th-pct CAGR -1.3% < 0                     |
| H015              | machine_learning_classification | us_sectors     | rejected_validation |          0.44 | 8.4%       | 0.68%         | 0.45         | -60.3%       | 0.45  | –     | –                |       1167 | WF Sharpe 0.45 < 0.5; DSR 0.45 < 0.9 after 23 trials; SPA p=0.41: does not beat benchmark; bootstrap 5th-pct CAGR -2.6% < 0                     |
| H003              | sector_rotation                 | us_sectors     | rejected_validation |          0.43 | 6.4%       | 0.52%         | 0.40         | -51.2%       | 0.20  | 0.51  | –                |        301 | WF Sharpe 0.40 < 0.5; DSR 0.20 < 0.9 after 37 trials; PBO 0.51 > 0.5; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -0.2% < 0     |
| H002              | cross_sectional_momentum        | global_assets  | rejected_validation |          0.55 | 4.6%       | 0.37%         | 0.35         | -44.9%       | 0.29  | 0.44  | –                |        205 | WF Sharpe 0.35 < 0.5; DSR 0.29 < 0.9 after 18 trials; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -1.1% < 0                     |
| H011              | dual_momentum                   | global_assets  | rejected_validation |          0.48 | 5.1%       | 0.41%         | 0.34         | -56.1%       | 0.15  | 0.89  | –                |        141 | WF Sharpe 0.34 < 0.5; DSR 0.15 < 0.9 after 55 trials; PBO 0.89 > 0.5; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -2.1% < 0     |
| H113              | vigilant_asset_allocation       | global_assets  | rejected_validation |          0.8  | 3.0%       | 0.24%         | 0.33         | -29.1%       | 0.03  | –     | –                |        185 | WF Sharpe 0.33 < 0.5; WF PSR 0.88 < 0.9; DSR 0.03 < 0.9 after 126 trials; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -1.7% < 0 |
| H109              | overnight_drift                 | global_assets  | rejected_validation |          0.46 | 1.9%       | 0.16%         | 0.30         | -19.3%       | 0.01  | –     | –                |      48952 | WF Sharpe 0.30 < 0.5; DSR 0.01 < 0.9 after 114 trials; SPA p=1.00: does not beat benchmark; bootstrap 5th-pct CAGR -0.1% < 0                    |
| H106              | crypto_funding_rates            | crypto_perp    | rejected_wf         |          0.75 | –          | –             | –            | –            | –     | –     | –                |         72 | walk-forward too short (946 days)                                                                                                               |
| H106b             | crypto_funding_rates            | crypto_perp    | rejected_screen     |          0.38 | –          | –             | –            | –            | –     | –     | –                |         28 | best research Sharpe 0.38 < 0.4                                                                                                                 |
| H110              | turn_of_month                   | global_assets  | rejected_screen     |          0.37 | –          | –             | –            | –            | –     | –     | –                |        824 | best research Sharpe 0.37 < 0.4                                                                                                                 |
| H005              | momentum_acceleration           | us_sectors     | rejected_screen     |          0.31 | –          | –             | –            | –            | –     | –     | –                |        390 | best research Sharpe 0.31 < 0.4                                                                                                                 |
| H103              | gap_reversal                    | us_sectors     | rejected_screen     |          0.2  | –          | –             | –            | –            | –     | –     | –                |       1532 | best research Sharpe 0.20 < 0.4                                                                                                                 |
| H013              | cross_asset_lead_lag            | us_sectors     | rejected_screen     |          0.11 | –          | –             | –            | –            | –     | –     | –                |       9425 | best research Sharpe 0.11 < 0.4                                                                                                                 |
| H008              | pairs_trading                   | us_sectors     | rejected_screen     |          0.03 | –          | –             | –            | –            | –     | –     | –                |        210 | best research Sharpe 0.03 < 0.4                                                                                                                 |
| H103c             | gap_continuation                | megacap_stocks | rejected_screen     |         -0.16 | –          | –             | –            | –            | –     | –     | –                |       1822 | best research Sharpe -0.16 < 0.4                                                                                                                |

## Research bottlenecks (blocked hypotheses)

- H105 market_microstructure: needs level-2 data; also unexploitable at retail latency
- H108 statistical_arbitrage_factor_residuals: needs survivorship-free 300+ stock universe
- H101 post_earnings_drift: SEC EDGAR requires a real contact email in every request; that cannot go in a public repo (would need a private Actions secret)
- H107 index_rebalancing: needs announcement/effective dates (same SEC/contact-email constraint or a paid source)
- H102 opening_range: accumulating 5-min bars since 2026-12-08 (Yahoo serves only 60 days); testable after ~2 years of archive
- H104 intraday_seasonality: accumulating 5-min bars since 2026-12-08; testable after ~2 years of archive

## Regime model (champion vs challenger)

```
{
 "production": "rule",
 "rule": {
  "vol_separation": 0.32636370654883157,
  "ret_separation": 0.01186936362936116,
  "counts": {
   "down_hivol": 1271,
   "down_lovol": 361,
   "up_hivol": 1145,
   "up_lovol": 3710
  }
 },
 "challenger_mixture": {
  "vol_separation": 0.21624178279012835,
  "ret_separation": 0.015690057710822006,
  "counts": {
   "calm": 3698,
   "normal": 1565,
   "stressed": 722
  }
 },
 "current": "down_hivol"
}
```