# XAUUSD Regime-Gated Reversion — 91-day Walk-Forward (TEST B)

v0 exhaustion-reversion + a LOW-volatility gate (only fade when the last completed 1-min ATR is in a low trailing percentile). Real ~62c per-tick spread + 3c/side slippage. Gross = mid-to-mid (zero cost).

- Frozen params (best IS 70/30): **W300_N200_z2.0_k2.0_slip0.03_vp50** (5 free params incl. vol_pct).
- Trials logged: **16** (`trials_regime.csv`). Runtime 62s.


## Does the calm gate help? (frozen params, FULL 91d)

| Metric | UNGATED v0 | REGIME-GATED |
|---|---|---|
| n | 2148 | 992 |
| net$/trade | -68.21 | -60.85 |
| net c/trade | -68.21 | -60.85 |
| gross c/trade | +3.20 | +10.07 |
| cost drag c | 71.41 | 70.92 |
| win% | 50.0 | 49.8 |
| avg win $ | 190.9 | 128.9 |
| avg loss $ | -327.8 | -249.1 |
| PF | 0.58 | 0.51 |
| Sharpe/trade | -0.210 | -0.270 |
| Sharpe ann | -19.54 | -17.07 |
| maxDD $ | 146225 | 60406 |
| total net $ | -146504 | -60358 |
| tgt/stop/hold% | 40/21/39 | 43/22/35 |

The gate cut trade count from 2148 to 992 (~28% of ticks pass the calm filter).


## Headline (gated, net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 992 | 325 | 556 |
| net$/trade | -60.85 | -62.27 | -87.21 |
| net c/trade | -60.85 | -62.27 | -87.21 |
| gross c/trade | +10.07 | +12.18 | -17.33 |
| cost drag c | 70.92 | 74.44 | 69.87 |
| win% | 49.8 | 54.8 | 45.7 |
| avg win $ | 128.9 | 129.4 | 96.1 |
| avg loss $ | -249.1 | -294.3 | -242.2 |
| PF | 0.51 | 0.53 | 0.33 |
| Sharpe/trade | -0.270 | -0.252 | -0.418 |
| Sharpe ann | -17.07 | -16.37 | -22.64 |
| maxDD $ | 60406 | 21188 | 48993 |
| total net $ | -60358 | -20237 | -48486 |
| tgt/stop/hold% | 43/22/35 | 46/22/31 | 41/26/33 |

## Walk-forward folds

| fold | train net$/trade | train n | picked params | test n | test net$/trade | test PF | test Sharpe |
|---|---|---|---|---|---|---|---|
| 1 | -26.15 | 134 | W300_N50_z2.5_k2.0_slip0.03_vp50 | 64 | -95.30 | 0.36 | -0.427 |
| 2 | -62.12 | 207 | W60_N200_z2.5_k2.0_slip0.03_vp30 | 85 | -74.73 | 0.28 | -0.406 |
| 3 | -50.13 | 88 | W300_N200_z2.5_k2.0_slip0.03_vp50 | 67 | -75.43 | 0.38 | -0.401 |
| 4 | -52.99 | 195 | W300_N50_z2.0_k2.0_slip0.03_vp30 | 98 | -77.87 | 0.34 | -0.438 |
| 5 | -48.84 | 305 | W60_N50_z2.5_k2.0_slip0.03_vp50 | 121 | -108.62 | 0.22 | -0.481 |
| 6 | -46.09 | 72 | W300_N200_z2.5_k2.0_slip0.03_vp30 | 34 | -81.19 | 0.44 | -0.349 |
| 7 | -47.56 | 158 | W300_N50_z2.5_k2.0_slip0.03_vp50 | 87 | -85.59 | 0.43 | -0.364 |

## Walk-forward correlation (WFC)

- Params compared (n>= 20 both halves): **16**
- **WFC(net $/trade) rho = 0.14** | WFC(Sharpe) rho = 0.87
- **rho ~ 0 => OVERFIT / no stable structure** across the parameter surface.


## Cost sensitivity (gated frozen trades)

**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -49.93 | 50.6 | 0.58 | -49531 |
| 40 | -29.93 | 52.7 | 0.73 | -29691 |
| 30 | -19.93 | 53.4 | 0.81 | -19771 |
| 20 | -9.93 | 54.8 | 0.90 | -9851 |
| 15 | -4.93 | 55.1 | 0.95 | -4891 |
| 10 | +0.07 | 55.9 | 1.00 | +69 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -47.82 | 55.4 | 0.62 | -15543 |
| 40 | -27.82 | 56.3 | 0.76 | -9043 |
| 30 | -17.82 | 56.3 | 0.84 | -5793 |
| 20 | -7.82 | 57.5 | 0.93 | -2543 |
| 15 | -2.82 | 57.8 | 0.97 | -918 |
| 10 | +2.18 | 57.8 | 1.02 | +707 |

**Break-even all-in cost:** FULL **10.1c**, OOS **12.2c**.


## Honest verdict

- Calm gate IMPROVED net expectancy vs ungated v0 (-68.2c -> -60.8c/trade full).
- Still a loser at real ~62c: walk-forward OOS -87.2c/trade (-48486$ over 556 trades).
- Gross edge +10.1c => break-even ~10c. Below raw spread — cheap execution cannot rescue it.
- WFC(net) rho=0.14: noise, nothing stable to tune.
