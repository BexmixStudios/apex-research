# apex-research

Quantitative research engine for Project APEX: hypothesis registry, multi-strategy
backtesting, walk-forward validation, overfitting-aware statistics, regime models,
portfolio research and paper trading. **Research and simulation only: no order execution.**

```
python -m apex.cli data      # download + validate prices (needs internet: runs on GitHub Actions)
python -m apex.cli cycle     # one research cycle -> results/REPORT.md, leaderboard.csv
python -m apex.cli queue     # prioritized hypothesis queue
python -m pytest -q tests    # 26 tests incl. causality, false-discovery and power checks
```

Add a hypothesis by appending to `config/hypotheses.yaml` **before** testing it.
See `docs/ARCHITECTURE.md` for design, criteria and limits.
