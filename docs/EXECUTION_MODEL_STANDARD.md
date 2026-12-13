# Execution model standard (engine v2.0.0)

This applies to every backtest, walk-forward, holdout and paper-trading simulation. It is research
simulation only: this repository contains no order-routing code.

## 1. Timestamps

| Stage | Definition |
|---|---|
| Signal time | Close of bar *t*. A strategy's target weights at row *t* may use data through that close, and nothing later (enforced by the look-ahead and truncation tests). Session strategies (`open_to_close`) may use the open of *t* only. |
| Order time | After the close of *t*. |
| Fill time | `next_open` (default): open of *t+1*. `next_close`: close of *t+1*. `close`: the close of *t* itself (market-on-close), allowed only when every input is known before the closing-auction cutoff. Kept for explicitly pre-close signals and for reproducing engine v1. |
| Return attribution | Holdings before the fill earn close(*t*) → fill. New holdings earn fill → close(*t+1*). The two segments are compounded exactly. |

Crypto: Yahoo daily bars close at 00:00 UTC. The next open is the first print of the next UTC day,
which in a continuous market is close to the prior close. Crypto bars include weekends (365 bars a year).

Session strategies (`open_to_close`, `close_to_open`) use the same print to decide and to fill. They are
classified `exploratory_same_print` and cannot go beyond the `exploratory_only` stage until intraday bars
allow a later fill (the 5-minute archive started on 2026-12-08).

## 2. Portfolio accounting

- Self-financing. State is a weight vector *h* on equity; cash = 1 − Σ*h*. No leverage (gross ≤ 1)
  unless a hypothesis pre-registers `max_gross`.
- Weights drift with prices between trades.
- A trade happens when (a) the target vector changes, (b) an earlier order was blocked or only partly
  filled, or (c) optionally, drift exceeds `drift_band`. A constant target is therefore held as
  buy-and-hold, not rebalanced daily.
- Costs are paid from equity. Fully fillable trades are sized so the post-cost weights equal the target.
- Borrow on shorts accrues per bar at `short_borrow_bps_yr / bars_per_year`.
- If a bar's loss reaches −100% of equity (only possible with leverage), the account is liquidated:
  the return is −1 and the simulation stops.

## 3. Missing data and liquidity

| Situation | Treatment |
|---|---|
| Asset has no price at the fill (gap in data, suspension, outage) | Not tradable that bar. The held position is marked at the last price. The trade is retried on later bars. |
| Asset has never had a price (pre-inception) | Cannot be bought. Equal-weight strategies divide by the number of *live* assets. |
| Liquidity | Traded notional per asset per bar ≤ `max_participation` (1%) × 20-day average dollar volume known before the bar. The remainder is retried later. |
| Unknown liquidity | Exits only. |

## 4. Costs

Per side, in bps of traded notional, plus square-root impact `impact_coef × √(participation %)`.

| Asset class | Base (engine v2) | Stress scenarios reported for every walk-forward |
|---|---|---|
| ETF | 1 bp + impact 5 | 1×, 2×, 3× |
| Stock | 3 bp + impact 10 | 1×, 2×, 3× |
| Crypto (Robinhood markup) | **50 bp** ("intermediate") + impact 10 | 25 (optimistic), 50, 95 (observed stress ≈ 1.9% round trip, one snapshot 2026-12-07), 150 (severe) |

The crypto numbers are assumptions, not measurements. They should be replaced by measured per-asset
distributions once spread observations exist (owner decision: those observations come from the owner's
brokerage session and must stay private).

## 5. Account profiles (research scenarios)

The profiles are $150, $500, $1,000, $5,000, $10,000, $25,000 and $100,000. They are scenarios for the
feasibility analysis in `SMALL_ACCOUNT_FEASIBILITY.md`, not instructions to fund anything. The broker
constraints were checked on 2026-12-13:

- Fractional shares: minimum **$1** per order. Eligible: most NMS-listed stocks and ETFs over $1 a share
  with market cap over $25M. Orders are handled "not held". In the owner's own trading log, fractional
  positions could not carry broker-side stop or OCO orders, which is why playbook rule P6 prefers whole
  shares. Whole-share sizing makes positions lumpy in small accounts.
- Crypto: cash-only (non-marginable, 100% maintenance). Minimum order $0.01–$0.03. Market orders are
  buffered (up to 1% buy, 5% sell). No stated percentage markup; the cost is in the spread.
- Pattern-day-trader rule: FINRA Regulatory Notice 26-10 replaced the PDT designation and the $25,000
  minimum with intraday margin standards. **Effective June 4, 2026**, with a member phase-in ending
  October 20, 2027. $2,000 remains the minimum equity for intraday trading on margin. A broker may still
  be phasing this in, so confirm with the broker before relying on it.
- No short selling in the small-account profiles (no margin-based strategies are registered).
