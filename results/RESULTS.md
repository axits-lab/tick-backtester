# XAUUSD Exhaustion-Reversion Backtest — RESULTS (v0)

First honest tick-level pass. Every number is **NET of real per-tick spread + $0.03/side slippage**. Fills: long enters at real ask / exits at real bid (short reverse). Gross (mid-to-mid) is shown ONLY as cost drag, never as a headline.

- Data: 4,584,384 ticks, ~7 days XAUUSD (OctaFX demo), 1 weekend gap.
- Split: first 70% IN-SAMPLE, last 30% OUT-OF-SAMPLE (touched once).
- Trials logged (multiple-testing N): **32** (see `trials.csv`).
- Chosen params (selected on IS by net $/trade): **W300_N200_z2.0_k2.0_slip0.03**.
- Slippage buffer: $0.03/side. Max hold: 300s. 1 lot = 100 oz ⇒ $/lot == cents-of-gold numerically.
- Runtime: 41s.


## Headline metrics (IS vs OOS, net of cost)

| Metric | IN-SAMPLE | OUT-OF-SAMPLE |
|---|---|---|
| n | 143 | 59 |
| net$/trade | 0.021 | -9.085 |
| net c/trade | 0.02 | -9.08 |
| gross$/trade | 34.559 | 26.102 |
| cost drag $ | 34.538 | 35.186 |
| win% | 56.6 | 52.5 |
| avg win $ | 173.31 | 229.23 |
| avg loss $ | -226.37 | -272.93 |
| PF | 1.00 | 0.93 |
| Sharpe/trade | 0.000 | -0.030 |
| Sharpe ann | 0.01 | -4.39 |
| maxDD $ | 2370.00 | 5008.00 |
| total $ | 3.00 | -536.00 |
| hold s | 216.4 | 190.6 |
| %tgt/%stop/%hold | 41/8/51 | 37/24/39 |

## OOS degradation vs IS

| Metric | IS | OOS | degradation |
|---|---|---|---|
| net $/trade | 0.021 | -9.085 | 43404% |
| profit factor | 1.00 | 0.93 | 7% |
| win rate | 56.6% | 52.5% | 7% |
| Sharpe/trade | 0.000 | -0.030 | 36900% |

## What this implies

- **Net expectancy is negative** — the strategy loses money after real cost. This is the expected, honest baseline: a 28c spread + 6c slippage eats the small reversion moves. It is a valid result, NOT a failure of the pipeline — do not tune it to look positive.
- OOS per-trade Sharpe is ~0 — no distinguishable edge out of sample, consistent with method-armor's warning that IS selection inflates results.
- Exit mix (IS): 41% hit target, 8% stopped, 51% timed out — tells us whether reversion actually completes or the max-hold dominates.

## Cost-drag reality

- Round-trip friction ≈ **34.5c/trade** in-sample (34.5 = spread ~28c + 2×3c slippage, IS avg). Gross expectancy is 34.56c/trade; net is 0.02c/trade. Friction is the whole story.
- The strategy must find gross moves that clear ~34c *after* the fade has already begun — a high bar at scalping horizons.


## Top trials (by IS net $/trade)

| trial | W | N | z | k | IS n | net$/trade | PF | Sharpe/trade | win% |
|---|---|---|---|---|---|---|---|---|---|
| 28 | 300 | 200 | 2.0 | 2.0 | 143 | 0.021 | 1.00 | 0.000 | 56.6 |
| 30 | 300 | 200 | 2.5 | 2.0 | 60 | -2.500 | 0.98 | -0.009 | 53.3 |
| 29 | 300 | 200 | 2.5 | 1.0 | 63 | -9.714 | 0.90 | -0.044 | 46.0 |
| 12 | 60 | 200 | 2.0 | 2.0 | 271 | -11.247 | 0.81 | -0.067 | 76.8 |
| 20 | 300 | 50 | 2.0 | 2.0 | 202 | -11.525 | 0.89 | -0.044 | 53.0 |
| 18 | 300 | 50 | 1.5 | 2.0 | 296 | -15.041 | 0.85 | -0.064 | 57.4 |
| 26 | 300 | 200 | 1.5 | 2.0 | 229 | -18.061 | 0.82 | -0.077 | 58.5 |
| 23 | 300 | 50 | 3.0 | 1.0 | 49 | -18.571 | 0.83 | -0.083 | 46.9 |

## Next experiments

1. **Halve the cost gate.** Re-run on a raw/ECN spread (~12–15c) — the probe says that alone could flip the sign. Cost, not signal, is the binding constraint; prove the strategy on the cheapest realistic execution first.
2. **Widen the target / hold time.** v0 fades toward the anchor (a small move). Test a partial-at-anchor + runner, longer max-hold, and a profit target set to a multiple of the round-trip cost (only take fades whose expected move > ~2× cost), so winners can actually clear friction.
3. **Tighten the entry gate.** Add the regime filter (calm/low-vol only, session-boundary suppression) and require a stronger imbalance-reversal magnitude, not just sign — fewer, higher-quality trades. Then re-validate with walk-forward (rolling windows) and a BHY Sharpe haircut on the real trial count.

## COST SENSITIVITY — does cheaper execution rescue v0?

Same frozen v0 trades (W300_N200_z2.0_k2.0_slip0.03), identical entry/exit timing, re-priced under a fixed all-in round-trip cost (spread+slippage+commission) instead of the real per-tick spread. Break-even all-in cost = the average gross reversion move captured per trade.

**FULL SAMPLE** (n=202 trades):

| all-in cost (¢) | net ¢/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 34.5 | -2.41 | -2.41 | 55.4 | 0.98 | -487 |
| 25.0 | +7.09 | +7.09 | 55.9 | 1.07 | +1432 |
| 20.0 | +12.09 | +12.09 | 56.4 | 1.12 | +2442 |
| 15.0 | +17.09 | +17.09 | 56.9 | 1.17 | +3452 |
| 12.0 | +20.09 | +20.09 | 57.4 | 1.21 | +4058 |
| 10.0 | +22.09 | +22.09 | 57.4 | 1.23 | +4462 |
| 6.0 | +26.09 | +26.09 | 57.9 | 1.28 | +5270 |

**OUT-OF-SAMPLE** (n=59 trades, touched-once params):

| all-in cost (¢) | net ¢/trade | net $/trade | win % | PF | total net $ |
|---|---|---|---|---|---|
| 34.5 | -8.40 | -8.40 | 52.5 | 0.93 | -496 |
| 25.0 | +1.10 | +1.10 | 52.5 | 1.01 | +65 |
| 20.0 | +6.10 | +6.10 | 52.5 | 1.05 | +360 |
| 15.0 | +11.10 | +11.10 | 54.2 | 1.09 | +655 |
| 12.0 | +14.10 | +14.10 | 54.2 | 1.12 | +832 |
| 10.0 | +16.10 | +16.10 | 54.2 | 1.14 | +950 |
| 6.0 | +20.10 | +20.10 | 54.2 | 1.17 | +1186 |

**Break-even all-in cost (net expectancy = 0):**

- Full sample: **32.1¢** round-trip.
- OOS: **26.1¢** round-trip.

**Verdict:** raw/ECN execution (~12–15¢) RESCUES v0 — net expectancy turns positive. At the real ~34.5¢ retail spread v0 loses; the average gross move (32.1¢ full / 26.1¢ OOS) is the cost ceiling below which v0 is net-positive. A raw account at ~12–15¢ sits below that ceiling.

