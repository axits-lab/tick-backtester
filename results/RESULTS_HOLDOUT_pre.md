# XAUUSD SINGLE-SHOT HOLD-OUT — 182-day `_pre` set (never seen before)

Dataset: `XAUUSD_ticks_pre.parquet` — **50,492,509 ticks**, 2025-10-08 -> 2026-04-08 (183 days of market time), gold **$3886-$5597**. Real per-tick bid/ask fills + 3c/side slippage. Median spread **72.7c** (vs 62c on the 90-day tuning set — this window is a HARDER cost environment).


**This is a single-shot test.** Parameters were frozen on the 90-day set and are inputs here; no grid, no re-selection, no tuning was performed on this data. Per method-armor the hold-out is now spent.


## Headline — frozen params on unseen data

| strategy | frozen params | n | gross c/trade | net c/trade @ real spread | win % | PF | Sharpe/trade | t | median hold (min) | max DD $ | total net $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| vol_squeeze | `bar15_sq30_trail2.5` | 281 | -102.1 | -193.8 | 38.1 | 0.79 | -0.088 | -1.48 | 107 | 72401 | -54458 |
| donchian_trend | `bar15_don20_trail2.5` | 525 | -41.7 | -139.1 | 38.5 | 0.86 | -0.053 | -1.21 | 109 | 129077 | -73009 |
| trend_pullback | `bar15_fast34_trail3.5` | 314 | +21.0 | -69.3 | 42.4 | 0.93 | -0.026 | -0.46 | 218 | 40110 | -21764 |
| round_number | `bar5_break_tgt4.0` | 922 | +42.7 | -63.4 | 33.1 | 0.94 | -0.024 | -0.73 | 35 | 105522 | -58415 |
| impulse_cont | `bar1_imp1.5_trail2.0` | 16178 | -11.4 | -102.6 | 29.8 | 0.63 | -0.142 | -18.03 | 5 | 1660660 | -1659634 |
| opening_range | `or30_stop1.5_tgt2.0` | 1118 | +12.5 | -66.5 | 40.5 | 0.79 | -0.096 | -3.21 | 5 | 76278 | -74338 |

## Regime test — does the 90-day result survive?

| strategy | 90d gross c/trade | **182d hold-out gross c/trade** | 90d WF-OOS net c | **182d net c @ real spread** | gross edge survived? |
|---|---|---|---|---|---|
| vol_squeeze | +200.6 | **-102.1** | +104.0 | **-193.8** | **NO — gross edge gone** |
| donchian_trend | +57.4 | **-41.7** | -34.9 | **-139.1** | **NO — gross edge gone** |
| trend_pullback | +84.9 | **+21.0** | -57.1 | **-69.3** | WEAKENED (25% of 90d) |
| round_number | +49.5 | **+42.7** | -97.7 | **-63.4** | YES (86% of 90d) |
| impulse_cont | -9.1 | **-11.4** | -94.3 | **-102.6** | still negative (control confirms) |
| opening_range | -23.2 | **+12.5** | -86.4 | **-66.5** | flipped positive (was noise) |

## Monthly breakdown (gross c/trade) — where the regimes bite

| strategy | 2025-10 | 2025-11 | 2025-12 | 2026-01 | 2026-02 | 2026-03 | 2026-04 |
|---|---|---|---|---|---|---|---|
| vol_squeeze | +11 (n=36) | +7 (n=53) | -263 (n=41) | +158 (n=44) | -54 (n=50) | -39 (n=43) | -1518 (n=14) |
| donchian_trend | -135 (n=74) | -110 (n=82) | -145 (n=92) | +5 (n=91) | -458 (n=79) | +704 (n=84) | -561 (n=23) |
| trend_pullback | -249 (n=41) | -286 (n=48) | +20 (n=60) | +225 (n=49) | +844 (n=51) | -184 (n=54) | -1347 (n=11) |
| round_number | +121 (n=136) | -24 (n=85) | +97 (n=91) | +279 (n=150) | +53 (n=178) | -133 (n=234) | -83 (n=48) |
| impulse_cont | -9 (n=2207) | -11 (n=2637) | -1 (n=2893) | -4 (n=2581) | -34 (n=2522) | -18 (n=2730) | +16 (n=608) |
| opening_range | +3 (n=140) | +17 (n=182) | +49 (n=217) | +3 (n=172) | +9 (n=182) | +11 (n=183) | -104 (n=42) |

## Cost sensitivity on the hold-out (frozen trades)


**vol_squeeze** — break-even all-in cost **-102.1c**

| all-in cost (c) | net c/trade | win % | PF |
|---|---|---|---|
| 73 | -174.76 | 38.8 | 0.81 |
| 62 | -164.06 | 38.8 | 0.82 |
| 40 | -142.06 | 39.1 | 0.84 |
| 20 | -122.06 | 39.1 | 0.86 |
| 15 | -117.06 | 39.9 | 0.87 |
| 10 | -112.06 | 40.2 | 0.87 |

**donchian_trend** — break-even all-in cost **-41.7c**

| all-in cost (c) | net c/trade | win % | PF |
|---|---|---|---|
| 73 | -114.41 | 38.9 | 0.89 |
| 62 | -103.71 | 38.9 | 0.90 |
| 40 | -81.71 | 39.2 | 0.92 |
| 20 | -61.71 | 39.2 | 0.94 |
| 15 | -56.71 | 39.6 | 0.94 |
| 10 | -51.71 | 40.0 | 0.95 |

**trend_pullback** — break-even all-in cost **+21.0c**

| all-in cost (c) | net c/trade | win % | PF |
|---|---|---|---|
| 73 | -51.65 | 43.0 | 0.95 |
| 62 | -40.95 | 43.0 | 0.96 |
| 40 | -18.95 | 43.3 | 0.98 |
| 20 | +1.05 | 43.6 | 1.00 |
| 15 | +6.05 | 43.6 | 1.01 |
| 10 | +11.05 | 43.6 | 1.01 |

**round_number** — break-even all-in cost **+42.7c**

| all-in cost (c) | net c/trade | win % | PF |
|---|---|---|---|
| 73 | -30.02 | 33.2 | 0.97 |
| 62 | -19.32 | 33.2 | 0.98 |
| 40 | +2.68 | 33.3 | 1.00 |
| 20 | +22.68 | 33.3 | 1.02 |
| 15 | +27.68 | 33.3 | 1.03 |
| 10 | +32.68 | 33.4 | 1.03 |

**impulse_cont** — break-even all-in cost **-11.4c**

| all-in cost (c) | net c/trade | win % | PF |
|---|---|---|---|
| 73 | -84.08 | 30.6 | 0.69 |
| 62 | -73.38 | 31.4 | 0.72 |
| 40 | -51.38 | 33.2 | 0.79 |
| 20 | -31.38 | 34.7 | 0.86 |
| 15 | -26.38 | 35.2 | 0.88 |
| 10 | -21.38 | 35.7 | 0.91 |

**opening_range** — break-even all-in cost **+12.5c**

| all-in cost (c) | net c/trade | win % | PF |
|---|---|---|---|
| 73 | -60.15 | 40.5 | 0.81 |
| 62 | -49.45 | 40.5 | 0.84 |
| 40 | -27.45 | 40.5 | 0.91 |
| 20 | -7.45 | 40.5 | 0.97 |
| 15 | -2.45 | 40.5 | 0.99 |
| 10 | +2.55 | 40.5 | 1.01 |

## Significance (no multiple-testing penalty needed — 6 pre-registered tests)

- **vol_squeeze**: net Sharpe/trade -0.088 over 281 trades, t=-1.48, p=0.138
- **donchian_trend**: net Sharpe/trade -0.053 over 525 trades, t=-1.21, p=0.224
- **trend_pullback**: net Sharpe/trade -0.026 over 314 trades, t=-0.46, p=0.644
- **round_number**: net Sharpe/trade -0.024 over 922 trades, t=-0.73, p=0.463
- **impulse_cont**: net Sharpe/trade -0.142 over 16178 trades, t=-18.03, p=0.000
- **opening_range**: net Sharpe/trade -0.096 over 1118 trades, t=-3.21, p=0.001

## Exit-reason mix

| strategy | target % | stop % | trail/flip % | maxhold % | avg hold (min) |
|---|---|---|---|---|---|
| vol_squeeze | 0 | 0 | 75 | 25 | 129 |
| donchian_trend | 0 | 0 | 77 | 23 | 127 |
| trend_pullback | 0 | 22 | 32 | 45 | 173 |
| round_number | 21 | 63 | 3 | 12 | 61 |
| impulse_cont | 0 | 0 | 100 | 0 | 8 |
| opening_range | 41 | 59 | 0 | 0 | 7 |

_Runtime 81s. Chunked into 7 segments with 2,000,000-row warmup and 400,000-row tail; trades filtered to the accept window so none are double-counted or truncated at a seam._

