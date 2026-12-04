# XAUUSD Momentum/Breakout (Donchian) — 91-day Walk-Forward (TEST A)

Trade WITH the move: Donchian-channel breakout on resampled bars, winners run on a trailing ATR stop, losers cut by the same stop. Real ~62c per-tick spread + 3c/side slippage, fills on real ask/bid. Gross = mid-to-mid (zero cost).

- Frozen params (best IS 70/30): **bar15_don20_trail2.5_atr14** (max_hold 120m).
- Trials logged: **12** (`trials_momentum.csv`). Runtime 47s.


## Headline (net of real ~62c spread)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 307 | 96 | 245 |
| net$/trade | -35.11 | -62.17 | -121.74 |
| net c/trade | -35.11 | -62.17 | -121.74 |
| gross c/trade | +43.14 | +12.85 | -44.91 |
| cost drag c | 78.26 | 75.02 | 76.84 |
| win% | 46.3 | 42.7 | 41.6 |
| avg win $ | 1481.7 | 1657.0 | 1507.0 |
| avg loss $ | -1340.5 | -1343.7 | -1283.5 |
| PF | 0.95 | 0.92 | 0.84 |
| Sharpe/trade | -0.019 | -0.032 | -0.066 |
| Sharpe ann | -0.67 | -1.14 | -2.37 |
| maxDD $ | 29960 | 24483 | 41820 |
| total net $ | -10780 | -5969 | -29827 |
| avg hold s | 5460 | 5445 | 5312 |
| tgt/stop/hold% | 0/0/52 | 0/0/49 | 0/0/51 |

## Walk-forward folds

| fold | train net$/trade | train n | picked params | test n | test net$/trade | test PF | test Sharpe |
|---|---|---|---|---|---|---|---|
| 1 | 19.53 | 83 | bar15_don20_trail1.5_atr14 | 35 | 21.48 | 1.03 | 0.013 |
| 2 | 85.90 | 129 | bar5_don20_trail3.5_atr14 | 64 | -216.07 | 0.70 | -0.151 |
| 3 | 229.72 | 52 | bar15_don20_trail2.5_atr14 | 34 | -188.11 | 0.76 | -0.110 |
| 4 | 86.59 | 54 | bar15_don20_trail3.5_atr14 | 38 | 44.39 | 1.07 | 0.022 |
| 5 | 41.06 | 70 | bar15_don20_trail3.5_atr14 | 36 | -424.85 | 0.59 | -0.184 |
| 6 | 137.65 | 43 | bar15_don55_trail3.5_atr14 | 18 | 300.07 | 1.47 | 0.130 |
| 7 | 150.06 | 39 | bar15_don55_trail3.5_atr14 | 20 | -107.44 | 0.87 | -0.057 |

## Walk-forward correlation (WFC)

- Params compared (n>= 20 both halves): **12**
- **WFC(net $/trade) rho = -0.20** | WFC(Sharpe) rho = -0.46
- **rho ~ 0 => OVERFIT / no stable structure** across the parameter surface.


## Gross edge vs cost

- FULL 91d gross **+43.14c/trade** vs cost drag 78c. Momentum's fat right tail: avg win $1482 vs avg loss $-1340, win rate 46%.


## Cost sensitivity (frozen trades)

**FULL 91d:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -16.86 | 46.3 | 0.98 | -5176 |
| 40 | +3.14 | 46.6 | 1.00 | +964 |
| 30 | +13.14 | 46.6 | 1.02 | +4034 |
| 20 | +23.14 | 47.2 | 1.03 | +7104 |
| 15 | +28.14 | 47.2 | 1.04 | +8639 |
| 10 | +33.14 | 47.2 | 1.05 | +10174 |

**OOS:**

| all-in cost (c) | net c/trade | win % | PF | total net $ |
|---|---|---|---|---|
| 60 | -47.15 | 42.7 | 0.94 | -4526 |
| 40 | -27.15 | 43.8 | 0.96 | -2606 |
| 30 | -17.15 | 43.8 | 0.98 | -1646 |
| 20 | -7.15 | 44.8 | 0.99 | -686 |
| 15 | -2.15 | 44.8 | 1.00 | -206 |
| 10 | +2.85 | 44.8 | 1.00 | +274 |

**Break-even all-in cost:** FULL **43.1c**, OOS **12.9c** (= avg gross move captured per trade).


## Honest verdict

- Real ~62c spread: FULL -35.1c/trade, walk-forward OOS -121.7c/trade (-29827$ over 245 trades). Loses at real cost.
- Gross (zero-cost) edge +43.1c/trade => break-even cost ~43c. Above raw/ECN spread — cheaper execution could make it viable.
- WFC(net) rho=-0.20: noise — nothing stable to tune.
