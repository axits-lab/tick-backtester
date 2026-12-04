"""Orchestrator: load -> features -> IS grid-search -> single OOS evaluation.

method-armor discipline enforced here:
- Time-ordered split: first 70% IN-SAMPLE, last 30% OUT-OF-SAMPLE.
- Every parameter combination is logged as a trial (the multiple-testing N).
- Params are chosen ONLY on IS; the winner is run ONCE on OOS.
- Reports net-of-cost metrics for IS and OOS; gross shown only as cost drag.
"""
from __future__ import annotations

import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_ticks, time_split, TickData
from features import build_features
from strategy import Params
from engine import run_backtest
from metrics import compute, Metrics

DATA = Path(__file__).resolve().parent.parent / "data" / "XAUUSD_ticks.csv"
OUT = Path(__file__).resolve().parent

# --- Free-param grid (<=4 free params: w_secs, n_ticks, z_thr, atr_k) ----------
GRID_W = [60, 300]          # anchor/std window (s)
GRID_N = [50, 200]          # imbalance window (ticks)
GRID_Z = [1.5, 2.0, 2.5, 3.0]
GRID_K = [1.0, 2.0]
SLIPPAGE = 0.03
MIN_TRADES_IS = 30          # eligibility floor for param selection


def _span_secs(td: TickData, lo: int, hi: int) -> float:
    return (td.time_ms[hi - 1] - td.time_ms[lo]) / 1000.0


def main() -> None:
    t0 = time.time()
    print(f"loading {DATA} ...")
    td = load_ticks(DATA)
    print(f"  {len(td):,} ticks, span {_span_secs(td, 0, len(td))/86400:.2f} days, "
          f"{td.segment.max()+1} segments")

    is_idx, oos_idx = time_split(td, 0.70)
    is_lo, is_hi = int(is_idx[0]), int(is_idx[-1]) + 1
    oos_lo, oos_hi = int(oos_idx[0]), int(oos_idx[-1]) + 1
    is_span = _span_secs(td, is_lo, is_hi)
    oos_span = _span_secs(td, oos_lo, oos_hi)
    print(f"  IS ticks {is_hi-is_lo:,} ({is_span/86400:.2f}d)  "
          f"OOS ticks {oos_hi-oos_lo:,} ({oos_span/86400:.2f}d)")

    trials: list[dict] = []
    feat_cache: dict[tuple[int, int], object] = {}
    trial_n = 0

    for w, n, z, k in itertools.product(GRID_W, GRID_N, GRID_Z, GRID_K):
        trial_n += 1
        key = (w, n)
        if key not in feat_cache:
            tf = time.time()
            feat_cache[key] = build_features(td, w, n)
            print(f"  [features W{w} N{n}] built in {time.time()-tf:.1f}s")
        f = feat_cache[key]
        p = Params(w_secs=w, n_ticks=n, z_thr=z, atr_k=k, slippage=SLIPPAGE)

        tr_is = run_backtest(f, td.bid, td.ask, td.mid, td.time_ms, td.segment,
                             is_lo, is_hi, p)
        m_is = compute(tr_is, is_span)
        row = {"trial": trial_n, "sample": "IS", **p_cols(p), **m_is.as_row()}
        trials.append(row)
        print(f"  trial {trial_n:2d} {p.label():34s} "
              f"IS n={m_is.n_trades:5d} net$/trade={m_is.net_exp_usd_lot:7.3f} "
              f"PF={m_is.profit_factor:5.2f}")

    trials_df = pd.DataFrame(trials)
    trials_df.to_csv(OUT / "trials.csv", index=False)

    # --- Select best IS params (net $/trade) among eligible (>=MIN_TRADES_IS) ---
    eligible = trials_df[trials_df["n_trades"] >= MIN_TRADES_IS]
    if eligible.empty:
        eligible = trials_df
    best = eligible.sort_values("net_exp_usd_lot", ascending=False).iloc[0]
    best_p = Params(w_secs=int(best.w_secs), n_ticks=int(best.n_ticks),
                    z_thr=float(best.z_thr), atr_k=float(best.atr_k), slippage=SLIPPAGE)
    print(f"\nBEST IS params: {best_p.label()} "
          f"(IS net$/trade={best.net_exp_usd_lot:.3f}, n={int(best.n_trades)})")

    m_is_best = _metrics_for(td, feat_cache, best_p, is_lo, is_hi, is_span)

    # --- OOS: touched exactly once, with the frozen IS-chosen params -----------
    print("Evaluating OOS (touched once) ...")
    m_oos = _metrics_for(td, feat_cache, best_p, oos_lo, oos_hi, oos_span)

    write_results(best_p, m_is_best, m_oos, trials_df, trial_n,
                  is_span, oos_span, len(td), time.time() - t0)
    print(f"\ndone in {time.time()-t0:.1f}s -> {OUT/'RESULTS.md'}")


def _metrics_for(td, cache, p, lo, hi, span) -> Metrics:
    f = cache[(p.w_secs, p.n_ticks)]
    tr = run_backtest(f, td.bid, td.ask, td.mid, td.time_ms, td.segment, lo, hi, p)
    return compute(tr, span)


def p_cols(p: Params) -> dict:
    return {"w_secs": p.w_secs, "n_ticks": p.n_ticks, "z_thr": p.z_thr, "atr_k": p.atr_k}


def _fmt(m: Metrics) -> dict:
    return {
        "n": m.n_trades,
        "net$/trade": f"{m.net_exp_usd_lot:.3f}",
        "net c/trade": f"{m.net_exp_cents:.2f}",
        "gross$/trade": f"{m.gross_exp_price*100:.3f}",
        "cost drag $": f"{m.cost_drag_price*100:.3f}",
        "win%": f"{m.win_rate*100:.1f}",
        "avg win $": f"{m.avg_win_usd:.2f}",
        "avg loss $": f"{m.avg_loss_usd:.2f}",
        "PF": f"{m.profit_factor:.2f}",
        "Sharpe/trade": f"{m.sharpe_per_trade:.3f}",
        "Sharpe ann": f"{m.sharpe_annual:.2f}",
        "maxDD $": f"{m.max_drawdown_usd:.2f}",
        "total $": f"{m.total_net_usd:.2f}",
        "hold s": f"{m.avg_hold_secs:.1f}",
        "%tgt/%stop/%hold": f"{m.pct_target*100:.0f}/{m.pct_stop*100:.0f}/{m.pct_maxhold*100:.0f}",
    }


def write_results(p: Params, m_is: Metrics, m_oos: Metrics, trials_df: pd.DataFrame,
                  n_trials: int, is_span: float, oos_span: float, n_ticks: int,
                  runtime: float) -> None:
    fi, fo = _fmt(m_is), _fmt(m_oos)
    keys = list(fi.keys())
    degr = _degradation(m_is, m_oos)

    lines = []
    lines.append("# XAUUSD Exhaustion-Reversion Backtest — RESULTS (v0)\n")
    lines.append("First honest tick-level pass. Every number is **NET of real per-tick "
                 "spread + $0.03/side slippage**. Fills: long enters at real ask / exits "
                 "at real bid (short reverse). Gross (mid-to-mid) is shown ONLY as cost "
                 "drag, never as a headline.\n")
    lines.append(f"- Data: {n_ticks:,} ticks, ~7 days XAUUSD (OctaFX demo), 1 weekend gap.\n"
                 f"- Split: first 70% IN-SAMPLE, last 30% OUT-OF-SAMPLE (touched once).\n"
                 f"- Trials logged (multiple-testing N): **{n_trials}** (see `trials.csv`).\n"
                 f"- Chosen params (selected on IS by net $/trade): **{p.label()}**.\n"
                 f"- Slippage buffer: ${p.slippage:.2f}/side. Max hold: {p.max_hold_secs}s. "
                 f"1 lot = 100 oz ⇒ $/lot == cents-of-gold numerically.\n"
                 f"- Runtime: {runtime:.0f}s.\n")

    lines.append("\n## Headline metrics (IS vs OOS, net of cost)\n")
    lines.append("| Metric | IN-SAMPLE | OUT-OF-SAMPLE |")
    lines.append("|---|---|---|")
    for k in keys:
        lines.append(f"| {k} | {fi[k]} | {fo[k]} |")

    lines.append("\n## OOS degradation vs IS\n")
    lines.append("| Metric | IS | OOS | degradation |")
    lines.append("|---|---|---|---|")
    for k, (a, b, d) in degr.items():
        lines.append(f"| {k} | {a} | {b} | {d} |")

    lines.append("\n## What this implies\n")
    lines.append(interpret(m_is, m_oos, p))

    lines.append("\n## Cost-drag reality\n")
    lines.append(
        f"- Round-trip friction ≈ **{m_is.cost_drag_cents:.1f}c/trade** in-sample "
        f"({m_is.cost_drag_cents:.1f} = spread ~28c + 2×3c slippage, IS avg). "
        f"Gross expectancy is {m_is.gross_exp_price*100:.2f}c/trade; net is "
        f"{m_is.net_exp_cents:.2f}c/trade. Friction is the whole story.\n"
        f"- The strategy must find gross moves that clear ~34c *after* the fade "
        f"has already begun — a high bar at scalping horizons.\n")

    lines.append("\n## Top trials (by IS net $/trade)\n")
    top = trials_df.sort_values("net_exp_usd_lot", ascending=False).head(8)
    lines.append("| trial | W | N | z | k | IS n | net$/trade | PF | Sharpe/trade | win% |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for _, r in top.iterrows():
        lines.append(f"| {int(r.trial)} | {int(r.w_secs)} | {int(r.n_ticks)} | "
                     f"{r.z_thr} | {r.atr_k} | {int(r.n_trades)} | "
                     f"{r.net_exp_usd_lot:.3f} | {r.profit_factor:.2f} | "
                     f"{r.sharpe_per_trade:.3f} | {r.win_rate*100:.1f} |")

    lines.append("\n## Next experiments\n")
    lines.append(next_steps())

    (OUT / "RESULTS.md").write_text("\n".join(lines) + "\n")


def _degradation(m_is: Metrics, m_oos: Metrics) -> dict:
    def d(a: float, b: float) -> str:
        if a == 0:
            return "n/a"
        return f"{(a - b) / abs(a) * 100:.0f}%"
    return {
        "net $/trade": (f"{m_is.net_exp_usd_lot:.3f}", f"{m_oos.net_exp_usd_lot:.3f}",
                        d(m_is.net_exp_usd_lot, m_oos.net_exp_usd_lot)),
        "profit factor": (f"{m_is.profit_factor:.2f}", f"{m_oos.profit_factor:.2f}",
                          d(m_is.profit_factor, m_oos.profit_factor)),
        "win rate": (f"{m_is.win_rate*100:.1f}%", f"{m_oos.win_rate*100:.1f}%",
                     d(m_is.win_rate, m_oos.win_rate)),
        "Sharpe/trade": (f"{m_is.sharpe_per_trade:.3f}", f"{m_oos.sharpe_per_trade:.3f}",
                         d(m_is.sharpe_per_trade, m_oos.sharpe_per_trade)),
    }


def interpret(m_is: Metrics, m_oos: Metrics, p: Params) -> str:
    verdict = []
    if m_oos.net_exp_usd_lot <= 0 or m_is.net_exp_usd_lot <= 0:
        verdict.append(
            "- **Net expectancy is negative** — the strategy loses money after real "
            "cost. This is the expected, honest baseline: a 28c spread + 6c slippage "
            "eats the small reversion moves. It is a valid result, NOT a failure of "
            "the pipeline — do not tune it to look positive.")
    else:
        verdict.append(
            "- Net expectancy is positive in-sample; treat with suspicion until it "
            "survives OOS and a multiple-testing haircut.")
    if m_oos.sharpe_per_trade < 0.05:
        verdict.append(
            "- OOS per-trade Sharpe is ~0 — no distinguishable edge out of sample, "
            "consistent with method-armor's warning that IS selection inflates results.")
    verdict.append(
        f"- Exit mix (IS): {m_is.pct_target*100:.0f}% hit target, "
        f"{m_is.pct_stop*100:.0f}% stopped, {m_is.pct_maxhold*100:.0f}% timed out — "
        f"tells us whether reversion actually completes or the max-hold dominates.")
    return "\n".join(verdict)


def next_steps() -> str:
    return (
        "1. **Halve the cost gate.** Re-run on a raw/ECN spread (~12–15c) — the probe "
        "says that alone could flip the sign. Cost, not signal, is the binding "
        "constraint; prove the strategy on the cheapest realistic execution first.\n"
        "2. **Widen the target / hold time.** v0 fades toward the anchor (a small move). "
        "Test a partial-at-anchor + runner, longer max-hold, and a profit target set to "
        "a multiple of the round-trip cost (only take fades whose expected move > ~2× "
        "cost), so winners can actually clear friction.\n"
        "3. **Tighten the entry gate.** Add the regime filter (calm/low-vol only, "
        "session-boundary suppression) and require a stronger imbalance-reversal "
        "magnitude, not just sign — fewer, higher-quality trades. Then re-validate with "
        "walk-forward (rolling windows) and a BHY Sharpe haircut on the real trial count.")


if __name__ == "__main__":
    main()
