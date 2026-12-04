# EURUSD Exhaustion-Reversion — CONTROL TEST (v0 mechanism that died on gold)

Same v0 exhaustion-reversion + cost engine, on **1,520,036 EURUSD ticks / 31 days**, real per-tick spread (**median 0.30 pips** = $3.0/lot round-trip) + 0.2 pip/side slippage. FX units: point 0.0001, 1 pip = $10/std lot (contract 100,000). Cost is ~20x cheaper than gold's 62 pips.


## THE CONTROL QUESTION

Gold reversion had a near-zero GROSS edge (~7 pips vs 62-pip cost). Was reversion killed by the SIGNAL or purely by COST? If reversion has real signal, it should show a positive GROSS edge and net-positive results at EURUSD's cheap spread.


## v0 (UNGATED) — the direct control

Frozen params (best IS 70/30): **W60_N200_z2.0_k1.0**; trials 32.

| Metric | FULL | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 1417 | 447 | 426 |
| net pips/trade | -0.837 | -0.793 | -0.978 |
| net $/trade | -8.37 | -7.93 | -9.78 |
| gross pips/trade | -0.042 | -0.059 | -0.059 |
| win% | 33.9 | 33.6 | 33.8 |
| avg win $ | 3.4 | 2.8 | 2.9 |
| avg loss $ | -14.6 | -13.4 | -16.4 |
| PF | 0.12 | 0.11 | 0.09 |
| Sharpe/trade | -0.681 | -0.721 | -0.611 |
| Sharpe ann | -88.03 | -94.98 | -51.91 |
| maxDD $ | 11852 | 3553 | 4170 |
| total net $ | -11867 | -3544 | -4166 |
| avg hold s | 72 | 74 | 94 |
| tgt/stop/hold% | 52/45/3 | 51/45/3 | 60/32/8 |

**WFC(net) rho = 0.62** (params compared 28), WFC(Sharpe) rho = 0.76.

Walk-forward folds:

| fold | train net$/trade | train n | picked | test n | test net pips | test PF |
|---|---|---|---|---|---|---|
| 1 | -7.81 | 88 | W60_N50_z2.5_k2.0 | 41 | -1.049 | 0.13 |
| 2 | -8.48 | 395 | W60_N50_z1.5_k2.0 | 259 | -1.016 | 0.06 |
| 3 | -7.98 | 229 | W60_N200_z2.5_k1.0 | 120 | -0.812 | 0.14 |
| 4 | -7.07 | 27 | W300_N50_z2.5_k2.0 | 6 | -2.183 | 0.13 |

Cost sensitivity (frozen trades), FULL:

| all-in cost (pips) | net pips/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 1.0 | -1.042 | -10.42 | 11.2 | 0.04 | -14770 |
| 0.7 | -0.742 | -7.42 | 29.1 | 0.12 | -10519 |
| 0.5 | -0.542 | -5.42 | 43.3 | 0.24 | -7685 |
| 0.3 | -0.342 | -3.42 | 52.4 | 0.44 | -4851 |
| 0.2 | -0.242 | -2.42 | 53.6 | 0.57 | -3434 |
| 0.1 | -0.142 | -1.42 | 54.8 | 0.72 | -2017 |

OOS:

| all-in cost (pips) | net pips/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 1.0 | -1.059 | -10.59 | 8.7 | 0.03 | -4732 |
| 0.7 | -0.759 | -7.59 | 28.4 | 0.09 | -3391 |
| 0.5 | -0.559 | -5.59 | 41.8 | 0.21 | -2497 |
| 0.3 | -0.359 | -3.59 | 51.2 | 0.40 | -1603 |
| 0.2 | -0.259 | -2.59 | 52.3 | 0.53 | -1156 |
| 0.1 | -0.159 | -1.59 | 53.5 | 0.69 | -709 |

**Break-even all-in cost:** FULL **-0.042 pips**, OOS **-0.059 pips**.


## Regime-gated variant (calm-only)

Frozen params (best IS 70/30): **W60_N50_z2.0_k2.0_vp50**; trials 16.

| Metric | FULL | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 387 | 127 | 154 |
| net pips/trade | -0.938 | -0.898 | -1.010 |
| net $/trade | -9.38 | -8.98 | -10.10 |
| gross pips/trade | -0.025 | -0.087 | -0.005 |
| win% | 18.3 | 13.4 | 17.5 |
| avg win $ | 1.5 | 1.5 | 1.6 |
| avg loss $ | -11.9 | -10.6 | -12.6 |
| PF | 0.03 | 0.02 | 0.03 |
| Sharpe/trade | -0.773 | -0.943 | -0.793 |
| Sharpe ann | -52.20 | -66.22 | -40.51 |
| maxDD $ | 3602 | 1139 | 1558 |
| total net $ | -3630 | -1140 | -1556 |
| avg hold s | 121 | 126 | 116 |
| tgt/stop/hold% | 57/29/14 | 51/32/16 | 53/33/14 |

**WFC(net) rho = 0.32** (params compared 12), WFC(Sharpe) rho = -0.22.

Walk-forward folds:

| fold | train net$/trade | train n | picked | test n | test net pips | test PF |
|---|---|---|---|---|---|---|
| 1 | -6.65 | 31 | W60_N50_z2.5_k2.0_vp30 | 8 | -1.225 | 0.01 |
| 2 | -7.23 | 73 | W60_N50_z2.0_k2.0_vp30 | 43 | -1.347 | 0.02 |
| 3 | -10.76 | 115 | W60_N50_z2.0_k2.0_vp50 | 75 | -0.881 | 0.04 |
| 4 | -10.02 | 66 | W60_N50_z2.5_k2.0_vp50 | 28 | -0.779 | 0.03 |

Cost sensitivity (frozen trades), FULL:

| all-in cost (pips) | net pips/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 1.0 | -1.025 | -10.25 | 2.8 | 0.01 | -3967 |
| 0.7 | -0.725 | -7.25 | 15.2 | 0.04 | -2806 |
| 0.5 | -0.525 | -5.25 | 33.6 | 0.12 | -2032 |
| 0.3 | -0.325 | -3.25 | 55.3 | 0.34 | -1258 |
| 0.2 | -0.225 | -2.25 | 59.7 | 0.50 | -871 |
| 0.1 | -0.125 | -1.25 | 62.3 | 0.69 | -484 |

OOS:

| all-in cost (pips) | net pips/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 1.0 | -1.087 | -10.87 | 2.4 | 0.02 | -1381 |
| 0.7 | -0.787 | -7.87 | 11.0 | 0.04 | -1000 |
| 0.5 | -0.587 | -5.87 | 25.2 | 0.10 | -746 |
| 0.3 | -0.387 | -3.87 | 52.0 | 0.27 | -492 |
| 0.2 | -0.287 | -2.87 | 54.3 | 0.41 | -365 |
| 0.1 | -0.187 | -1.87 | 58.3 | 0.58 | -238 |

**Break-even all-in cost:** FULL **-0.025 pips**, OOS **-0.087 pips**.


## VERDICT — signal or cost?

- **Gross edge is ~0 (-0.04 pips/trade)** even before cost. Reversion has NO real signal on EURUSD either — it was killed by the SIGNAL, not only by cost. Cheap execution does not resurrect a signal that is not there.
- Net-of-real-cost walk-forward is NEGATIVE (-0.978 pips/trade): even at ~0.3-pip cost the signal does not clear friction out of sample.
- WFC rho = 0.62 -> some stable structure across halves (unlike gold's ~0) — worth more data.
- **Direct gold comparison:** gold v0 = gross ~+7 pips, break-even ~7 pips, net -65 pips at 62-pip cost, WFC ~0. See numbers above for EURUSD.

_Runtime 4s._

