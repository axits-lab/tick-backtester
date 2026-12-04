# tick-backtester

A tick-level backtesting and validation engine for short-horizon gold (XAUUSD) and FX
strategies, written in Python with NumPy and pandas.

## Direction

The backtester below is the starting point. The project now centres on a **ground-truth
tick market simulator**, with a **fork-the-future leak validator** as its first user.

- **Simulator.** Seeded and deterministic. It will model Hawkes-style tick arrivals,
  regime-switching volatility, order-flow-driven quote updates with discrete price steps,
  a spread state machine (sessions, 5 PM New York rollover, news-like spikes), daily
  breaks and weekend gaps. It can generate a market with zero edge, or with an edge of
  known size planted in it.
- **Fork test.** From one shared history, the simulator generates many alternative
  futures. An honest strategy makes the same decision at time *t* whichever future
  follows, so any difference is a look-ahead leak. This catches bugs such as a 10:07
  tick reading the 10:00–10:15 bar close, without instrumenting the strategy.
- **Calibration.** The simulator is held to aggregate statistics measured on real
  tick data (`calibration/targets.json`). The raw ticks are not in this repository.

Planned acceptance targets (not yet measured): generated statistics within 10% of the
calibration targets; 20 injected look-ahead bug patterns all caught with zero false
alarms on 100 clean strategies; zero-edge markets show no significant edge and a planted
edge is recovered within a set tolerance; the existing seven strategies stay net-negative
on generated data, as on real data; the same seed always gives identical output.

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

No market data is included in this repository. Put tick files with `time_msc, bid, ask`
columns into `data/` (ignored by git). The planned simulator removes the need for real
data: every result will be reproducible offline from a seed.

## Calibration targets

`calibration/targets.json` holds aggregate statistics only, computed by
`calibration/compute_targets.py` from tick data kept on the author's machine. Each
dataset entry covers one instrument and period:

| Dataset | Ticks | Trading days |
|---|---|---|
| `XAUUSD_2025-10-08_2026-04-08` | 50.5M | 156 |
| `XAUUSD_2026-04-09_2026-07-08` | 23.9M | 78 |
| `EURUSD_2026-06-08_2026-07-08` | 1.5M | 27 (small sample) |

Statistics per dataset: spread percentiles by UTC hour and session; the rollover spread
profile around 17:00 New York; news-like spread spikes (episodes over 3x and 5x the
hourly median: rate, duration, peak); tick inter-arrival percentiles, burstiness and a
fitted Hawkes branching ratio; volatility clustering (autocorrelation of |1-min returns|
at 1/5/30/60 min); tail shape (kurtosis and 0.1%/99.9% quantiles of 1-min and 5-min
returns); bid-ask bounce, zero-change share and price-step distribution; daily breaks;
weekend and holiday gaps. Exact definitions are stored in the JSON's `definitions` block.

The two gold periods differ noticeably (for example, volatility clustering at lag 60 is
0.26 vs 0.11, and median spread is 0.73 vs 0.62). That spread is a useful guide to how
tight a calibration tolerance can sensibly be.

To regenerate (needs `scipy` as well):

```sh
python calibration/compute_targets.py --instrument XAUUSD --input data/XAUUSD_ticks.parquet
```

## Scope

Research and simulation only. No live trading, no broker connection, no real
accounts, and no machine-learning models.

## Requirements

Python 3.11+: `pip install -r requirements.txt` (numpy, pandas, pyarrow, scipy).

## License

MIT. See `LICENSE`.
