"""Cost-sensitivity sweep on the frozen v0 winner.

Re-prices the EXACT SAME v0 trades (identical entry/exit timing) under a range of
simulated fixed ALL-IN round-trip costs, replacing the real per-tick spread. Each
trade's gross mid-to-mid PnL is fixed; net at cost C (cents) = gross - C/100 (price).

Break-even all-in cost (where net expectancy = 0) = mean gross move per trade in
cents = mean(gross_price)*100. Reported for full sample and OOS separately.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from data_loader import load_ticks, time_split, CONTRACT_OZ
from features import build_features
from strategy import Params
from engine import run_backtest

DATA = Path(__file__).resolve().parent.parent / "data" / "XAUUSD_ticks.csv"
OUT = Path(__file__).resolve().parent

# Frozen IS-chosen winner from run.py (do NOT re-tune here).
FROZEN = Params(w_secs=300, n_ticks=200, z_thr=2.0, atr_k=2.0, slippage=0.03)
COST_LEVELS_CENTS = [34.5, 25.0, 20.0, 15.0, 12.0, 10.0, 6.0]  # all-in round-trip


def sweep(gross_price: np.ndarray) -> list[dict]:
    rows = []
    for c in COST_LEVELS_CENTS:
        net_price = gross_price - c / 100.0        # subtract fixed all-in cost
        usd = net_price * CONTRACT_OZ              # per 1.0 lot
        wins = usd[usd > 0]
        losses = usd[usd < 0]
        gp, gl = wins.sum(), -losses.sum()
        rows.append({
            "cost_cents": c,
            "net_exp_cents": float(net_price.mean() * 100),
            "net_exp_usd": float(usd.mean()),
            "win_rate": float((usd > 0).mean()),
            "profit_factor": float(gp / gl) if gl > 0 else float("inf"),
            "total_usd": float(usd.sum()),
            "n": int(len(usd)),
        })
    return rows


def breakeven_cents(gross_price: np.ndarray) -> float:
    return float(gross_price.mean() * 100)


def _gross_for(td, f, lo, hi) -> np.ndarray:
    tr = run_backtest(f, td.bid, td.ask, td.mid, td.time_ms, td.segment, lo, hi, FROZEN)
    return np.array([t.gross_price for t in tr])


def main() -> None:
    td = load_ticks(DATA)
    f = build_features(td, FROZEN.w_secs, FROZEN.n_ticks)
    is_idx, oos_idx = time_split(td, 0.70)
    oos_lo, oos_hi = int(oos_idx[0]), int(oos_idx[-1]) + 1

    gross_full = _gross_for(td, f, 0, len(td))
    gross_oos = _gross_for(td, f, oos_lo, oos_hi)

    full_rows = sweep(gross_full)
    oos_rows = sweep(gross_oos)
    be_full = breakeven_cents(gross_full)
    be_oos = breakeven_cents(gross_oos)

    section = _render(full_rows, oos_rows, be_full, be_oos,
                      len(gross_full), len(gross_oos))
    _append(section)

    print(section)
    print(f"\nbreak-even all-in cost: full={be_full:.1f}c  OOS={be_oos:.1f}c")


def _tbl(rows: list[dict]) -> list[str]:
    out = ["| all-in cost (¢) | net ¢/trade | net $/trade | win % | PF | total net $ |",
           "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['cost_cents']:.1f} | {r['net_exp_cents']:+.2f} | "
                   f"{r['net_exp_usd']:+.2f} | {r['win_rate']*100:.1f} | "
                   f"{r['profit_factor']:.2f} | {r['total_usd']:+.0f} |")
    return out


def _render(full, oos, be_full, be_oos, n_full, n_oos) -> str:
    verdict = ("raw/ECN execution (~12–15¢) RESCUES v0 — net expectancy turns positive"
               if be_full >= 15.0 else
               "raw/ECN execution (~12–15¢) is necessary but may not be sufficient")
    lines = []
    lines.append("\n## COST SENSITIVITY — does cheaper execution rescue v0?\n")
    lines.append(f"Same frozen v0 trades ({FROZEN.label()}), identical entry/exit timing, "
                 f"re-priced under a fixed all-in round-trip cost (spread+slippage+"
                 f"commission) instead of the real per-tick spread. Break-even all-in "
                 f"cost = the average gross reversion move captured per trade.\n")
    lines.append(f"**FULL SAMPLE** (n={n_full} trades):\n")
    lines += _tbl(full)
    lines.append(f"\n**OUT-OF-SAMPLE** (n={n_oos} trades, touched-once params):\n")
    lines += _tbl(oos)
    lines.append("\n**Break-even all-in cost (net expectancy = 0):**\n")
    lines.append(f"- Full sample: **{be_full:.1f}¢** round-trip.")
    lines.append(f"- OOS: **{be_oos:.1f}¢** round-trip.\n")
    lines.append(f"**Verdict:** {verdict}. At the real ~34.5¢ retail spread v0 loses; "
                 f"the average gross move ({be_full:.1f}¢ full / {be_oos:.1f}¢ OOS) is the "
                 f"cost ceiling below which v0 is net-positive. A raw account at ~12–15¢ "
                 f"sits {'below' if be_full > 15 else 'near/above'} that ceiling.\n")
    return "\n".join(lines)


def _append(section: str) -> None:
    path = OUT / "RESULTS.md"
    text = path.read_text()
    marker = "\n## COST SENSITIVITY"
    if marker in text:                 # idempotent: replace prior sweep
        text = text[: text.index(marker)]
    path.write_text(text.rstrip() + "\n" + section + "\n")


if __name__ == "__main__":
    main()
