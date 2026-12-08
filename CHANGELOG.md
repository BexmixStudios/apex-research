# Changelog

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
