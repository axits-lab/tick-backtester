# tick-backtester

A tick-level backtesting and validation engine for short-horizon gold (XAUUSD) and FX
strategies, written in Python with NumPy and pandas.

Most retail backtests fill on the mid price, tune on the same data they report, and
quietly ignore how many variants were tried. At a holding period of seconds to hours,
that is enough to turn a losing strategy into a beautiful equity curve. This project
is built the other way round: **costs first, unseen data last, every trial counted.**

## What it does

- **Real-quote fills.** Longs enter at the ask and exit at the bid (shorts the
  reverse), tick by tick, plus a configurable adverse slippage buffer. Gross
  (mid-to-mid) P&L is reported only to show how much cost dragged.
- **Causal features only.** Rolling fair-value anchor, stretch z-score and signed
  tick-flow imbalance use only past and current ticks. Time-based windows never reach
  across weekend gaps.
- **Event-driven engines.** A single-position engine for the exhaustion-reversion
  strategy, plus a generic engine (trailing stops, targets, max hold) shared by six
  momentum/volatility strategies: volatility squeeze, Donchian trend, trend pullback,
  round-number breaks, impulse continuation and opening range.
- **Validation harness.**
  - time-ordered 70/30 in-sample / out-of-sample split, with the OOS slice run once;
  - rolling walk-forward, re-picking parameters on each training window;
  - walk-forward correlation, which checks whether the in-sample parameter ranking
    predicts out-of-sample at all;
  - every parameter combination logged as a trial (`results/trials*.csv`), so the
    multiple-testing count is explicit;
  - single-shot hold-out on a frozen parameter set;
  - cost sweeps that find each strategy's break-even round-trip cost.

## What it has found so far

The engine has done its main job, which is refusing to flatter strategies:

- The exhaustion-reversion strategy broke even in-sample and lost about **$9 per
  trade out-of-sample**, because round-trip cost (~$35) was larger than the gross
  edge (~$34). See `results/RESULTS.md`.
- Across six momentum/volatility strategies, every one was net-negative at a
  realistic spread. On a later, never-seen 6-month hold-out, the gross edges that
  had looked promising on the 90-day tuning set disappeared. See
  `results/RESULTS_battery.md` and `results/RESULTS_HOLDOUT_pre.md`.

## Layout

| Path | What it is |
|---|---|
| `backtest/data_loader.py` | Loads `time, bid, ask` tick files (CSV or Parquet), time splits |
| `backtest/cost_model.py`, `cost_sweep.py` | Fill prices, slippage, break-even cost sweeps |
| `backtest/features.py` | Causal feature engineering |
| `backtest/strategy*.py`, `strat_*.py` | Strategy signal rules |
| `backtest/engine.py`, `engine_generic.py`, `engine_momentum.py` | Event-driven engines |
| `backtest/run.py` | IS grid search → single OOS evaluation |
| `backtest/walkforward.py`, `battery.py`, `holdout_pre.py` | Walk-forward, strategy battery, hold-out |
| `backtest/metrics.py` | Net-of-cost metrics (PF, Sharpe, drawdown, hold time…) |
| `results/` | Result write-ups and trial logs from earlier runs |

## Data

No market data is included in this repository. Put tick files with `time, bid, ask`
columns into `data/` (ignored by git). Planned next: a seeded synthetic tick generator
so every result can be reproduced offline from a seed.

## Scope

Research and simulation only. No live trading, no broker connection, no real
accounts, and no machine-learning models.

## Requirements

Python 3.11+: `pip install -r requirements.txt` (numpy, pandas, pyarrow).

## License

MIT. See `LICENSE`.
