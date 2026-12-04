# XAUUSD round_number — 91-day Walk-Forward

Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive result is a hypothesis, not proof.

- Frozen params (best IS 70/30): **bar5_break_tgt4.0**. Trials: 8. Runtime 25s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 386 | 120 | 235 |
| net$/trade | -27.11 | -6.56 | -97.69 |
| gross c/trade | +49.52 | +70.32 | -24.74 |
| win% | 32.1 | 32.5 | 39.6 |
| avg win $ | 2005 | 2096 | 1594 |
| avg loss $ | -989 | -1019 | -1205 |
| PF | 0.96 | 0.99 | 0.87 |
| Sharpe/trade | -0.018 | -0.004 | -0.063 |
| maxDD $ | 31651 | 18122 | 45319 |
| total net $ | -10464 | -787 | -22957 |
| tgt/stop/trail/hold% | 24/66/3/7 | 23/64/4/8 | 26/54/4/15 |

## Walk-forward folds

| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |
|---|---|---|---|---|---|---|
| 1 | 78.35 | 88 | bar5_fade_tgt4.0 | 31 | 200.76 | 1.33 |
| 2 | 185.08 | 56 | bar15_fade_tgt2.0 | 34 | 7.01 | 1.01 |
| 3 | 276.25 | 59 | bar15_fade_tgt2.0 | 23 | -114.37 | 0.83 |
| 4 | -41.97 | 57 | bar15_fade_tgt2.0 | 24 | -384.40 | 0.56 |
| 5 | 327.44 | 52 | bar15_break_tgt4.0 | 34 | -582.94 | 0.53 |
| 6 | -86.34 | 85 | bar5_break_tgt4.0 | 51 | -60.74 | 0.91 |
| 7 | -101.15 | 104 | bar5_break_tgt2.0 | 38 | 140.93 | 1.33 |

## WFC
- params compared: 8; **WFC(net) rho = 0.85**, WFC(Sharpe) rho = 0.54

## Cost sensitivity (frozen trades)
**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -10.48 | 32.1 | 0.98 | -4044 |
| 40 | +9.52 | 32.6 | 1.01 | +3676 |
| 30 | +19.52 | 32.6 | 1.03 | +7536 |
| 20 | +29.52 | 32.6 | 1.05 | +11396 |
| 15 | +34.52 | 32.6 | 1.05 | +13326 |
| 10 | +39.52 | 32.6 | 1.06 | +15256 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | +10.32 | 32.5 | 1.02 | +1238 |
| 40 | +30.32 | 32.5 | 1.05 | +3638 |
| 30 | +40.32 | 32.5 | 1.06 | +4838 |
| 20 | +50.32 | 32.5 | 1.08 | +6038 |
| 15 | +55.32 | 32.5 | 1.09 | +6638 |
| 10 | +60.32 | 32.5 | 1.09 | +7238 |

**Break-even all-in cost:** FULL **49.5c**, OOS **70.3c**.

