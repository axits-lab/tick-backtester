# XAUUSD vol_squeeze — 91-day Walk-Forward

Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive result is a hypothesis, not proof.

- Frozen params (best IS 70/30): **bar15_sq30_trail2.5**. Trials: 8. Runtime 26s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 138 | 43 | 133 |
| net$/trade | +118.63 | +96.04 | +103.98 |
| gross c/trade | +200.57 | +169.18 | +180.76 |
| win% | 39.9 | 46.5 | 36.8 |
| avg win $ | 2129 | 1865 | 2107 |
| avg loss $ | -1214 | -1442 | -1065 |
| PF | 1.16 | 1.12 | 1.15 |
| Sharpe/trade | 0.056 | 0.048 | 0.049 |
| maxDD $ | 13153 | 6451 | 19016 |
| total net $ | 16371 | 4130 | 13830 |
| tgt/stop/trail/hold% | 0/0/82/18 | 0/0/84/16 | 0/5/70/26 |

## Walk-forward folds

| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |
|---|---|---|---|---|---|---|
| 1 | -64.00 | 32 | bar15_sq30_trail2.5 | 16 | 237.46 | 1.25 |
| 2 | 73.44 | 29 | bar15_sq30_trail2.5 | 9 | 134.59 | 1.21 |
| 3 | 200.42 | 25 | bar15_sq30_trail2.5 | 16 | -82.77 | 0.89 |
| 4 | 2.70 | 71 | bar5_sq30_trail2.5 | 44 | -295.87 | 0.43 |
| 5 | 82.86 | 50 | bar15_sq50_trail3.5 | 19 | 768.75 | 2.14 |
| 6 | 710.89 | 35 | bar15_sq30_trail3.5 | 14 | 441.19 | 1.62 |
| 7 | 905.40 | 29 | bar15_sq30_trail3.5 | 15 | 158.60 | 1.23 |

## WFC
- params compared: 8; **WFC(net) rho = 0.12**, WFC(Sharpe) rho = 0.04

## Cost sensitivity (frozen trades)
**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | +140.57 | 39.9 | 1.20 | +19398 |
| 40 | +160.57 | 40.6 | 1.23 | +22158 |
| 30 | +170.57 | 40.6 | 1.24 | +23538 |
| 20 | +180.57 | 42.0 | 1.26 | +24918 |
| 15 | +185.57 | 42.0 | 1.27 | +25608 |
| 10 | +190.57 | 42.0 | 1.28 | +26298 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | +109.18 | 46.5 | 1.14 | +4695 |
| 40 | +129.18 | 48.8 | 1.17 | +5555 |
| 30 | +139.18 | 48.8 | 1.19 | +5985 |
| 20 | +149.18 | 48.8 | 1.20 | +6415 |
| 15 | +154.18 | 48.8 | 1.21 | +6630 |
| 10 | +159.18 | 48.8 | 1.22 | +6845 |

**Break-even all-in cost:** FULL **200.6c**, OOS **169.2c**.

