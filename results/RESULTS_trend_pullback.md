# XAUUSD trend_pullback — 91-day Walk-Forward

Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive result is a hypothesis, not proof.

- Frozen params (best IS 70/30): **bar15_fast34_trail3.5**. Trials: 8. Runtime 40s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 160 | 45 | 240 |
| net$/trade | +5.41 | -374.92 | -57.09 |
| gross c/trade | +84.88 | -298.52 | +20.64 |
| win% | 41.2 | 33.3 | 38.8 |
| avg win $ | 2052 | 1926 | 1491 |
| avg loss $ | -1447 | -1526 | -1037 |
| PF | 1.01 | 0.63 | 0.91 |
| Sharpe/trade | 0.002 | -0.178 | -0.034 |
| maxDD $ | 26283 | 23228 | 27200 |
| total net $ | 866 | -16871 | -13701 |
| tgt/stop/trail/hold% | 0/21/40/39 | 0/20/51/29 | 0/15/70/16 |

## Walk-forward folds

| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |
|---|---|---|---|---|---|---|
| 1 | 49.50 | 39 | bar15_fast34_trail3.5 | 20 | -321.58 | 0.71 |
| 2 | 39.75 | 37 | bar15_fast34_trail3.5 | 16 | -524.73 | 0.44 |
| 3 | 125.01 | 73 | bar5_fast34_trail3.5 | 44 | 318.19 | 1.69 |
| 4 | 238.98 | 80 | bar5_fast34_trail3.5 | 51 | 104.26 | 1.23 |
| 5 | 608.52 | 38 | bar15_fast34_trail3.5 | 16 | 5.29 | 1.01 |
| 6 | 617.12 | 32 | bar15_fast34_trail3.5 | 18 | -376.19 | 0.63 |
| 7 | 180.79 | 121 | bar5_fast20_trail2.5 | 75 | -153.39 | 0.73 |

## WFC
- params compared: 8; **WFC(net) rho = -0.79**, WFC(Sharpe) rho = -0.77

## Cost sensitivity (frozen trades)
**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | +24.88 | 42.5 | 1.03 | +3981 |
| 40 | +44.88 | 44.4 | 1.05 | +7181 |
| 30 | +54.88 | 44.4 | 1.07 | +8781 |
| 20 | +64.88 | 44.4 | 1.08 | +10381 |
| 15 | +69.88 | 44.4 | 1.09 | +11181 |
| 10 | +74.88 | 44.4 | 1.09 | +11981 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -358.52 | 33.3 | 0.64 | -16134 |
| 40 | -338.52 | 33.3 | 0.66 | -15234 |
| 30 | -328.52 | 33.3 | 0.67 | -14784 |
| 20 | -318.52 | 33.3 | 0.68 | -14334 |
| 15 | -313.52 | 33.3 | 0.68 | -14109 |
| 10 | -308.52 | 33.3 | 0.68 | -13884 |

**Break-even all-in cost:** FULL **84.9c**, OOS **-298.5c**.

