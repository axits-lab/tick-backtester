# XAUUSD opening_range — 91-day Walk-Forward

Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive result is a hypothesis, not proof.

- Frozen params (best IS 70/30): **or30_stop1.5_tgt2.0**. Trials: 8. Runtime 9s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 572 | 165 | 525 |
| net$/trade | -88.26 | -110.09 | -86.35 |
| gross c/trade | -23.22 | -42.83 | -22.08 |
| win% | 37.6 | 35.8 | 28.4 |
| avg win $ | 519 | 528 | 580 |
| avg loss $ | -454 | -465 | -350 |
| PF | 0.69 | 0.63 | 0.66 |
| Sharpe/trade | -0.175 | -0.213 | -0.183 |
| maxDD $ | 51727 | 19033 | 48172 |
| total net $ | -50483 | -18165 | -45334 |
| tgt/stop/trail/hold% | 38/62/0/0 | 36/64/-0/0 | 28/71/0/0 |

## Walk-forward folds

| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |
|---|---|---|---|---|---|---|
| 1 | -64.80 | 129 | or30_stop1.5_tgt2.0 | 49 | -44.76 | 0.83 |
| 2 | -44.41 | 100 | or30_stop1.5_tgt2.0 | 69 | -97.04 | 0.66 |
| 3 | -69.33 | 150 | or30_stop1.0_tgt2.0 | 89 | -75.81 | 0.63 |
| 4 | -74.48 | 197 | or15_stop1.0_tgt2.0 | 96 | -73.98 | 0.65 |
| 5 | -71.10 | 202 | or15_stop1.0_tgt2.0 | 94 | -112.10 | 0.54 |
| 6 | -88.53 | 133 | or30_stop1.5_tgt4.0 | 47 | -72.80 | 0.80 |
| 7 | -49.79 | 144 | or30_stop1.0_tgt4.0 | 81 | -106.64 | 0.58 |

## WFC
- params compared: 8; **WFC(net) rho = -0.40**, WFC(Sharpe) rho = 0.34

## Cost sensitivity (frozen trades)
**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -83.22 | 37.6 | 0.70 | -47604 |
| 40 | -63.22 | 37.6 | 0.76 | -36164 |
| 30 | -53.22 | 37.6 | 0.80 | -30444 |
| 20 | -43.22 | 37.6 | 0.83 | -24724 |
| 15 | -38.22 | 37.6 | 0.85 | -21864 |
| 10 | -33.22 | 37.6 | 0.87 | -19004 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -102.83 | 35.8 | 0.65 | -16967 |
| 40 | -82.83 | 35.8 | 0.71 | -13667 |
| 30 | -72.83 | 35.8 | 0.74 | -12017 |
| 20 | -62.83 | 35.8 | 0.77 | -10367 |
| 15 | -57.83 | 35.8 | 0.78 | -9542 |
| 10 | -52.83 | 35.8 | 0.80 | -8717 |

**Break-even all-in cost:** FULL **-23.2c**, OOS **-42.8c**.

