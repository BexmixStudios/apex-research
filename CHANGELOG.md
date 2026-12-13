# Changelog

## 0.3.0 (2026-12-12)
The research queue was empty (every registered hypothesis tested, the rest blocked by data), so this
release adds new ideas that need only the daily data the runner already downloads.
- New strategies: `turn_of_month`, `halloween` (calendar, use only the weekday calendar, never prices),
  `vol_managed` (inverse-volatility exposure with a rebalance interval), `vaa` (Keller-Keuning
  Vigilant Asset Allocation), `inverse_vol` (naive risk parity). All pass the look-ahead test; new
  calendar test for turn-of-month.
- Registered H110-H116: turn of month, volatility-managed SPY and BTC, VAA, stock/bond/gold risk parity,
  'Sell in May', BTC/ETH dual momentum. Grids are 1-2 trials each (13 trials total) to limit the
  Deflated Sharpe penalty.

## 0.2.0 (2026-12-08)
- Session engine: `open_to_close` (enter at the open, exit at the close; round-trip costs) and
  `close_to_open` (overnight only). Tested for same-day causality and session decomposition.
- New strategies: gap reversal/continuation, overnight drift, crypto funding filter and funding contrarian.
- Data probe from the runner: Deribit and Hyperliquid funding history reachable; Binance (451), Bybit, BitMEX
  and SEC EDGAR (403) blocked. Yahoo serves 2 years of hourly and 60 days of 5-minute bars.
- Daily Deribit BTC/ETH funding download; 5-minute bar archive for 14 liquid ETFs (committed under data/intraday).
- Unblocked H103 (gaps), H106 (funding), added H109 (overnight). H101/H107 stay blocked (SEC needs a contact email).

## 0.1.1 (2026-12-08)
Fixes found by reviewing the first real-data cycle:
- Crypto strategies are now tested against holding BTC (SPA test and holdout), not against nothing.
- Survivorship-biased universes stop at `validated_wf_biased`: no holdout opening, no paper trading.
- Holdout must not trail the benchmark's Sharpe by more than 0.3.
- Screen counts rebalancing trades, so always-invested strategies are no longer rejected for "1 trade".
- Crypto walk-forward uses 3-year training windows (short history).
- H018–H021, H023, H024 re-queued. Earlier results stay in the log, and their trials still count
  toward the Deflated Sharpe penalty. H018 and H024 already used their one holdout opening, which stays logged.

## 0.1.0 (2026-12-08)
Initial engine.
