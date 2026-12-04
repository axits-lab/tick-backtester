# XAUUSD impulse_cont — 91-day Walk-Forward

Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive result is a hypothesis, not proof.

- Frozen params (best IS 70/30): **bar1_imp1.5_trail2.0**. Trials: 8. Runtime 71s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 8124 | 2475 | 2391 |
| net$/trade | -83.78 | -76.04 | -94.30 |
| gross c/trade | -9.07 | -0.76 | -19.27 |
| win% | 29.6 | 30.6 | 29.9 |
| avg win $ | 453 | 463 | 678 |
| avg loss $ | -310 | -314 | -424 |
| PF | 0.62 | 0.65 | 0.68 |
| Sharpe/trade | -0.173 | -0.148 | -0.127 |
| maxDD $ | 682727 | 195122 | 243120 |
| total net $ | -680653 | -188191 | -225460 |
| tgt/stop/trail/hold% | 0/0/100/0 | 0/0/100/0 | 0/13/86/1 |

## Walk-forward folds

| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |
|---|---|---|---|---|---|---|
| 1 | -88.59 | 699 | bar1_imp2.5_trail3.0 | 315 | -56.78 | 0.80 |
| 2 | -30.97 | 605 | bar1_imp2.5_trail3.0 | 296 | -175.42 | 0.48 |
| 3 | -18.44 | 132 | bar5_imp2.5_trail3.0 | 66 | -235.80 | 0.65 |
| 4 | -96.33 | 1598 | bar1_imp1.5_trail2.0 | 982 | -93.94 | 0.55 |
| 5 | -61.56 | 681 | bar1_imp2.5_trail3.0 | 297 | -106.68 | 0.72 |
| 6 | -70.09 | 650 | bar1_imp2.5_trail3.0 | 325 | -89.36 | 0.72 |
| 7 | 18.18 | 194 | bar5_imp1.5_trail3.0 | 110 | 117.20 | 1.24 |

## WFC
- params compared: 8; **WFC(net) rho = -0.57**, WFC(Sharpe) rho = 0.69

## Cost sensitivity (frozen trades)
**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -69.07 | 30.7 | 0.67 | -561093 |
| 40 | -49.07 | 32.6 | 0.75 | -398613 |
| 30 | -39.07 | 33.3 | 0.79 | -317373 |
| 20 | -29.07 | 34.3 | 0.84 | -236133 |
| 15 | -24.07 | 34.7 | 0.86 | -195513 |
| 10 | -19.07 | 35.0 | 0.89 | -154893 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -60.76 | 31.8 | 0.71 | -150371 |
| 40 | -40.76 | 33.7 | 0.79 | -100871 |
| 30 | -30.76 | 34.3 | 0.84 | -76121 |
| 20 | -20.76 | 35.2 | 0.89 | -51371 |
| 15 | -15.76 | 35.4 | 0.91 | -38996 |
| 10 | -10.76 | 35.7 | 0.94 | -26621 |

**Break-even all-in cost:** FULL **-9.1c**, OOS **-0.8c**.

