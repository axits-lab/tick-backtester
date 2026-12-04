# XAUUSD donchian_trend — 91-day Walk-Forward

Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive result is a hypothesis, not proof.

- Frozen params (best IS 70/30): **bar15_don20_trail2.5**. Trials: 8. Runtime 46s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 259 | 86 | 194 |
| net$/trade | -22.45 | -204.61 | -34.95 |
| gross c/trade | +57.37 | -127.61 | +43.77 |
| win% | 39.8 | 38.4 | 40.7 |
| avg win $ | 2081 | 2016 | 2022 |
| avg loss $ | -1411 | -1587 | -1448 |
| PF | 0.97 | 0.79 | 0.96 |
| Sharpe/trade | -0.011 | -0.099 | -0.015 |
| maxDD $ | 26392 | 26392 | 28772 |
| total net $ | -5815 | -17596 | -6780 |
| tgt/stop/trail/hold% | 0/0/77/23 | 0/0/81/19 | 0/6/67/27 |

## Walk-forward folds

| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |
|---|---|---|---|---|---|---|
| 1 | -124.59 | 132 | bar5_don20_trail3.5 | 59 | -38.69 | 0.95 |
| 2 | 126.74 | 29 | bar15_don55_trail2.5 | 14 | 18.56 | 1.02 |
| 3 | 183.61 | 46 | bar15_don20_trail2.5 | 29 | -227.98 | 0.76 |
| 4 | -51.31 | 49 | bar15_don20_trail2.5 | 32 | 54.62 | 1.09 |
| 5 | 94.55 | 57 | bar15_don20_trail3.5 | 28 | 142.45 | 1.13 |
| 6 | 340.79 | 35 | bar15_don55_trail3.5 | 13 | 149.89 | 1.14 |
| 7 | 162.50 | 31 | bar15_don55_trail3.5 | 19 | -306.84 | 0.72 |

## WFC
- params compared: 8; **WFC(net) rho = -0.65**, WFC(Sharpe) rho = -0.77

## Cost sensitivity (frozen trades)
**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -2.63 | 39.8 | 1.00 | -680 |
| 40 | +17.37 | 40.2 | 1.02 | +4500 |
| 30 | +27.37 | 40.2 | 1.03 | +7090 |
| 20 | +37.37 | 41.7 | 1.05 | +9680 |
| 15 | +42.37 | 41.7 | 1.05 | +10975 |
| 10 | +47.37 | 41.7 | 1.06 | +12270 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -187.61 | 38.4 | 0.81 | -16134 |
| 40 | -167.61 | 39.5 | 0.83 | -14414 |
| 30 | -157.61 | 39.5 | 0.83 | -13554 |
| 20 | -147.61 | 40.7 | 0.84 | -12694 |
| 15 | -142.61 | 40.7 | 0.85 | -12264 |
| 10 | -137.61 | 40.7 | 0.85 | -11834 |

**Break-even all-in cost:** FULL **57.4c**, OOS **-127.6c**.

