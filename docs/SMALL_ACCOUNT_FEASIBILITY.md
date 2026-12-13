# Small-account feasibility (research scenarios, SIMULATED)

Profiles: $150, $500, $1,000, $5,000, $10,000, $25,000, $100,000. These are scenarios, not funding
instructions. No owner account data is in this public repository; the owner-specific review is in the
private Drive folder.

**No strategy is validated.** The dollar figures below use engine 2.1.0 walk-forward results from
strategies that were rejected (the DSR test failed). They show scale effects only and are not
expectations. Machine-readable table: `results/feasibility.csv` (`python scripts/feasibility.py <ids>`).

## Broker constraints that matter at small size

(Checked 2026-12-13; see `EXECUTION_MODEL_STANDARD.md` §5.)

| Constraint | Effect |
|---|---|
| Fractional shares, minimum $1 per order (NMS stocks and ETFs over $1/share, market cap over $25M) | A 3-ETF portfolio is placeable from about $3; rebalance trades under $1 cannot be placed. At $150, 3 positions of $50 make the smallest useful rebalance (~5% of a position) $2.50: feasible. |
| Fractional positions could not carry broker-side stop/OCO orders (owner's trading log) | Strategies needing hard stops must use whole shares, which is impractical below a few thousand dollars for $100+ ETFs. The registered strategies do not use stops; they rebalance on signals. |
| Crypto cash-only, minimum order about $0.01–$0.03 | Granularity is no constraint. **Spread is the binding cost.** |
| PDT rule replaced by FINRA intraday margin standards (Notice 26-10, effective 2026-06-04, phase-in to 2027-10-20); $2,000 minimum for intraday margin trading | No registered strategy day-trades; overnight-holding strategies are unaffected at any size. |
| No shorting / leverage in small profiles | All registered strategies are long-only, gross ≤ 1. |

## Two illustrative strategies (rejected; scale illustration only)

| Account | GPT001 crypto momentum: sim $/yr | worst drawdown $ | cost $/yr (50 bps/side) | H114 risk parity: sim $/yr | worst drawdown $ | cost $/yr |
|---|---|---|---|---|---|---|
| $150 | $74.60 | −$68.28 | $11.12 | $11.88 | −$33.75 | $0.01 |
| $500 | $248.68 | −$227.60 | $37.08 | $39.61 | −$112.50 | $0.05 |
| $1,000 | $497.36 | −$455.20 | $74.16 | $79.23 | −$225.01 | $0.10 |
| $5,000 | $2,486.78 | −$2,276.01 | $370.81 | $396.15 | −$1,125.04 | $0.50 |
| $10,000 | $4,973.55 | −$4,552.03 | $741.63 | $792.29 | −$2,250.09 | $0.99 |
| $25,000 | $12,433.88 | −$11,380.06 | $1,854.06 | $1,980.73 | −$5,625.22 | $2.48 |
| $100,000 | $49,735.52 | −$45,520.26 | $7,416.25 | $7,922.92 | −$22,500.88 | $9.93 |

Simulated walk-forward out-of-sample periods: 2017-11 to 2022-12 (GPT001), 2005-03 to 2022-12 (H114). GPT001 turns over 14.6× a year,
so costs take 7.4% a year at 50 bps per side; its CAGR falls from 49.7% to 40.3% at 95 bps. H114 turns
over 0.9× a year and costs are negligible.

## Conclusions

1. **Percentages scale; dollars do not.** At $150, even the strongest *rejected* simulation is worth
   about $75 a year before tax, against a simulated worst drawdown of about $68. The same strategy at
   $10,000 is worth about $5,000 a year with a $4,550 drawdown. At small size the research is about
   learning, not income.
2. **Crypto spreads dominate small crypto strategies.** A weekly-rotating 2-coin strategy pays about 7%
   a year at 50 bps per side and about 14% at 95 bps. A one-off 1.9% round-trip spread (playbook rule
   P8) on a 1–3% expected move makes most discretionary crypto trades negative-expectancy before they
   start.
3. **Low-turnover allocation (risk parity, trend timing) is the only kind where account size does not
   change the economics.** Costs are near zero at every size, but expected returns are modest (simulated
   about 8% a year at about 0.9 Sharpe), and none has passed validation.
4. **Many simultaneous positions are feasible through fractional shares down to about $150, but not
   with broker-side stops.**
5. Fixed daily or monthly profit quotas (1% a day, 4% a month) are not research objectives. No validated
   evidence supports them, and chasing them forces trading activity that costs money at this size.
