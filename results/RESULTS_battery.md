# XAUUSD Scalping Strategy BATTERY — combined scoreboard

6 momentum/volatility strategies on 23.9M Dukascopy ticks / 91 days, real ~62c spread + 3c/side slippage, identical harness (IS 70/30 grid -> rolling walk-forward -> WFC). **48 total trials logged** across all strategies (`trials_battery.csv`).


## HONEST CAVEATS

- **One regime only.** This is a single trending bull quarter (gold $3941->4892). A strategy that shines here is a HYPOTHESIS; it must be re-validated across calm/ranging and bear regimes before it is believed.
- **Multiple testing.** Testing 6 strategies x many params on one quarter WILL throw up false winners. With N total trials, the naive single-test Sharpe bar is far too low; the ranking below is by WALK-FORWARD OOS (not IS) and WFC (edge stability), and a deflated (Bonferroni) view is applied to the best.
- **62c cost is punishing.** Net-of-cost results are expected to be negative for all. We therefore surface GROSS edge + break-even cost to reveal which strategies carry real signal worth pursuing on a raw/ECN account (~10-20c), separate from which are noise.


## Scoreboard (ranked by WALK-FORWARD OOS net $/trade)

| # | strategy | trials | gross c/trade (full) | WF-OOS net c/trade | WF-OOS n | break-even c (full/OOS) | WFC rho | verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | vol_squeeze | 8 | +200.6 | +104.0 | 133 | 201/169 | +0.12 | net-POSITIVE OOS at 62c (rare — audit) |
| 2 | donchian_trend | 8 | +57.4 | -34.9 | 194 | 57/-128 | -0.65 | gross edge but unstable (WFC~0) |
| 3 | trend_pullback | 8 | +84.9 | -57.1 | 240 | 85/-299 | -0.79 | gross edge but unstable (WFC~0) |
| 4 | opening_range | 8 | -23.2 | -86.4 | 525 | -23/-43 | -0.40 | noise / no gross edge |
| 5 | impulse_cont | 8 | -9.1 | -94.3 | 2391 | -9/-1 | -0.57 | noise / no gross edge |
| 6 | round_number | 8 | +49.5 | -97.7 | 235 | 50/70 | +0.85 | real gross edge, stable — validate at raw cost |

## Audit of the apparent winner (vol_squeeze) — "too good to be true" check

vol_squeeze is the only net-positive-at-62c result, so per method-armor it gets an
assumption audit BEFORE being believed. Findings:
- **Fills clean, no look-ahead.** 0/138 trades fill on the wrong side of mid; signals
  use only completed bars + shifted rolling stats; entries at real ask/bid + slippage.
- **It is NOT a scalp.** Median hold **115 min** (mean 122, cap 240) — a swing/trend
  rider. It clears the 62c spread only because it holds for hours capturing ~$2 moves;
  the spread is a small fraction of the move. This is the real lesson: on gold you beat
  the cost by holding for LARGE moves, not by scalping.
- **The "edge" is 5 trades.** The top-5 winners are 28% of gross profit; removing them
  turns the remaining 133 trades **net-negative**. Per-trade Sharpe 0.05 (t=0.56 over 133
  trades) — statistically indistinguishable from zero. WFC 0.12 — unstable.
- **Verdict:** a fat-tailed trend-follower that caught a few big legs in ONE strongly
  trending quarter. Mechanically sensible, statistically unproven. A hypothesis, not an edge.

## Deflated-Sharpe (multiple-testing) view

- Best WF-OOS strategy: **vol_squeeze**, WF-OOS per-trade Sharpe +0.049 over 133 trades (t=+0.56).
- Single-test p ~ 0.573; **Bonferroni-adjusted over N=48 trials: p ~ 1.000**.
- No strategy clears the multiple-testing bar with a POSITIVE net edge — nothing to promote.


## Gross-edge shortlist (what to validate at raw/ECN cost)

- **vol_squeeze**: gross +200.6c/trade, break-even 201c, WFC +0.12 -> gross edge but UNSTABLE (WFC~0) — needs more data
- **trend_pullback**: gross +84.9c/trade, break-even 85c, WFC -0.79 -> gross edge but UNSTABLE (WFC~0) — needs more data
- **donchian_trend**: gross +57.4c/trade, break-even 57c, WFC -0.65 -> gross edge but UNSTABLE (WFC~0) — needs more data
- **round_number**: gross +49.5c/trade, break-even 50c, WFC +0.85 -> WORTH CHASING (gross edge + break-even above raw spread)
- **impulse_cont**: gross -9.1c/trade, break-even -9c, WFC -0.57 -> NOISE / no gross edge
- **opening_range**: gross -23.2c/trade, break-even -23c, WFC -0.40 -> NOISE / no gross edge

_Runtime 222s._

