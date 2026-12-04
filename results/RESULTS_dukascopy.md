# XAUUSD Exhaustion-Reversion — Dukascopy 91-day Walk-Forward (v0)

Honest validation on **23.9M ticks / 91 days** (2026-04-09 -> 07-08), real per-tick Dukascopy spread (**median ~62c**) + $0.03/side slippage. Longs fill at real ask / exit at real bid. Gross = mid-to-mid (zero cost), shown only to expose the cost drag.

- Frozen params (best on IS 70/30 by net $/trade): **W300_N50_z2.0_k2.0_slip0.03**.
- Trials logged: **32** (`trials_dukascopy.csv`). Runtime 60s.
- 1 lot = 100 oz => $/lot == cents-of-gold numerically.


## Headline (net of real ~62c spread + slippage)

| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |
|---|---|---|---|
| n | 3073 | 910 | 1260 |
| net$/trade | -65.02 | -82.97 | -81.12 |
| net c/trade | -65.02 | -82.97 | -81.12 |
| gross c/trade | +7.41 | -10.53 | -8.96 |
| cost drag c | 72.43 | 72.44 | 72.15 |
| win% | 49.1 | 49.3 | 50.0 |
| avg win $ | 196.1 | 188.8 | 159.5 |
| avg loss $ | -317.3 | -347.7 | -321.8 |
| PF | 0.60 | 0.53 | 0.50 |
| Sharpe/trade | -0.202 | -0.246 | -0.269 |
| Sharpe ann | -22.42 | -26.72 | -21.90 |
| maxDD $ | 200833 | 78010 | 104293 |
| total net $ | -199815 | -75507 | -102206 |
| tgt/stop/hold% | 38/20/41 | 38/23/38 | 43/30/27 |

## Walk-forward folds (sliding train -> test, OOS aggregated)

| fold | train net$/trade | train n | picked params | test n | test net$/trade | test PF | test Sharpe |
|---|---|---|---|---|---|---|---|
| 1 | -24.19 | 66 | W300_N200_z3.0_k2.0_slip0.03 | 31 | -63.46 | 0.65 | -0.171 |
| 2 | -45.79 | 191 | W300_N200_z2.5_k2.0_slip0.03 | 101 | -38.64 | 0.76 | -0.110 |
| 3 | -28.59 | 76 | W300_N200_z3.0_k1.0_slip0.03 | 80 | -128.42 | 0.29 | -0.530 |
| 4 | -57.76 | 375 | W60_N200_z3.0_k2.0_slip0.03 | 245 | -67.11 | 0.43 | -0.285 |
| 5 | -53.72 | 649 | W60_N50_z2.5_k2.0_slip0.03 | 240 | -88.29 | 0.44 | -0.278 |
| 6 | -62.48 | 702 | W300_N50_z2.0_k2.0_slip0.03 | 345 | -93.57 | 0.50 | -0.277 |
| 7 | -59.89 | 360 | W300_N50_z2.5_k1.0_slip0.03 | 218 | -74.09 | 0.54 | -0.270 |

## Walk-forward correlation (WFC) — overfit check

- Params compared (n>= 20 trades both halves): **32**
- **WFC(net $/trade) rho = -0.04**  |  WFC(Sharpe) rho = 0.83
- **rho ~ 0 => OVERFIT / no stable structure.** IS parameter ranking does not carry to OOS; any 'best' param is noise selection.


## Gross-vs-net and the cost gate

- FULL 91d: gross **+7.41c/trade**, net **-65.02c/trade**, cost drag **72.4c**. The real spread (62c) alone dwarfs the gross move.


## Cost sensitivity (re-price frozen trades at fixed all-in cost)

**FULL 91d:**

| all-in cost (c) | net c/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 60 | -52.59 | -52.59 | 50.2 | 0.66 | -161606 |
| 40 | -32.59 | -32.59 | 52.0 | 0.77 | -100146 |
| 30 | -22.59 | -22.59 | 53.0 | 0.84 | -69416 |
| 20 | -12.59 | -12.59 | 54.1 | 0.91 | -38686 |
| 15 | -7.59 | -7.59 | 54.5 | 0.94 | -23321 |
| 10 | -2.59 | -2.59 | 55.0 | 0.98 | -7956 |

**OOS (last 30%):**

| all-in cost (c) | net c/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 60 | -70.53 | -70.53 | 50.4 | 0.58 | -64183 |
| 40 | -50.53 | -50.53 | 52.0 | 0.68 | -45983 |
| 30 | -40.53 | -40.53 | 52.9 | 0.74 | -36883 |
| 20 | -30.53 | -30.53 | 53.7 | 0.80 | -27783 |
| 15 | -25.53 | -25.53 | 54.0 | 0.83 | -23233 |
| 10 | -20.53 | -20.53 | 54.7 | 0.86 | -18683 |

**Break-even all-in cost (net expectancy = 0):** FULL **7.4c**, OOS **-10.5c**. (= average gross reversion move captured.)

- Break-even (7c) is BELOW even raw/ECN spreads (~12-15c) -> no realistic execution rescues v0 on this data; the gross edge is too small.


## Honest verdict

- At the real ~62c Dukascopy spread v0 is a **decisive loser**: -65.0c/trade full (-199815 $ over 3073 trades), walk-forward OOS -81.1c/trade.
- The problem is NOT only cost: gross (zero-cost) expectancy is just +7.4c/trade, so break-even cost is ~7c — below any realistic spread. The signal has essentially no gross edge at scale.
- WFC ~ 0 confirms the parameter surface is noise: there is nothing stable to tune. This is the method-armor overfit signature.
- Conclusion: **v0 exhaustion-reversion, as specified, is not viable on gold** at this horizon/cost. Do not proceed to paper/live. Rework the signal or the instrument, do not tune params.

## Note vs the earlier $4110 sample

The 7-day OctaFX sample (range ~$4021-4203, low-vol) showed gross ~+32c/trade; here on 91 high-vol days (range $3941-4892) gross collapses to +7.4c/trade over 3073 trades. The fat gross edge in the small sample was small-sample luck / a calmer regime, not a stable edge. With thousands of trades the reversion edge is ~zero even before cost.


## Next moves

1. **Attack the gross edge, not the cost.** Break-even is below raw spreads, so cheaper execution cannot save this. Re-specify the entry: require a much larger stretch and a genuine imbalance *reversal magnitude*, target a multiple of ATR (not the drifting anchor), and add the calm/low-vol regime gate — test whether ANY variant produces gross > ~40c/trade at scale.
2. **Segment by regime/volatility.** The gross edge existed in the calm $4110 week and vanished in the high-vol quarter. Bucket trades by realized-vol percentile and session; if reversion only pays in low-vol windows, gate to those and re-measure walk-forward — a smaller, conditional strategy may survive.
3. **Question the instrument.** With a 62c retail spread and ~0c gross edge, XAUUSD scalping reversion looks structurally dead. Run the same harness on EURUSD (far tighter spread) or on a momentum/continuation variant before investing more in gold mean-reversion.
