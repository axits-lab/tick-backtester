# tick-backtester

A tick-level backtesting engine for short-horizon FX / gold strategies, written in Python
(NumPy + pandas). Fills are on real bid/ask per tick plus a slippage buffer; results are
reported net of cost only.

> TODO (Axit): replace this paragraph with your own description of the project and its goals.

## Layout

- `backtest/engine.py`, `engine_generic.py`, `engine_momentum.py`: event-driven single-position engines
- `backtest/cost_model.py`, `cost_sweep.py`: spread + slippage cost model and sweeps
- `backtest/features.py`, `strategy*.py`, `strat_*.py`: features and strategy signal rules
- `backtest/walkforward.py`, `holdout_pre.py`, `battery.py`: walk-forward and holdout validation
- `backtest/metrics.py`: net-of-cost performance metrics
- `results/`: earlier result write-ups and trial logs (multiple-testing record)

## Data

No market data is included. `backtest/data_loader.py` reads tick files
(`time, bid, ask` columns) in CSV or Parquet from `data/`.

## Requirements

Python 3.11+, numpy, pandas, pyarrow.
