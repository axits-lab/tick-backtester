"""SINGLE-SHOT HOLD-OUT TEST on the never-touched 182-day `_pre` dataset.

method-armor rule: the hold-out is frozen and touched EXACTLY ONCE. So this script
does NO grid search, NO tuning and NO strategy selection. For each battery strategy
it takes the parameter label that was already frozen on the 90-day set and runs that
single combo over 2025-10-08 -> 2026-04-08 (50.5M ticks), which the earlier research
never loaded.

Why this matters: every conclusion in RESULTS_battery.md came from ONE trending bull
quarter ($3941->4892). The `_pre` window contains a blow-off top to $5,596 AND a ~30%
crash back to $3,941 - i.e. the calm/ranging/bear regimes the battery explicitly said
it needed before any result could be believed.

Memory: 50.5M ticks x build_static's Python lists would need ~10GB, so the stream is
processed in chunks with
  - a WARMUP prefix (rolling features converge before any trade is accepted), and
  - a TAIL suffix (an accepted trade can always run to its real exit),
then trades are filtered to the accept window so nothing is double-counted or cut off.
"""
from __future__ import annotations

import gc
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from data_loader import TickData, GAP_SPLIT_MS, CONTRACT_OZ
from engine import build_static, Trade
from engine_generic import run_generic
from metrics import compute

import strat_orb, strat_squeeze, strat_donchian, strat_pullback, strat_impulse, strat_roundnum

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "dukascopy" / "XAUUSD_ticks_pre.parquet"
OUT = Path(__file__).resolve().parent

# Params frozen on the 90-day set (from RESULTS_<name>.md "Frozen params").
# These are INPUTS here - not re-selected, not re-ranked.
FROZEN = {
    "vol_squeeze":    "bar15_sq30_trail2.5",
    "donchian_trend": "bar15_don20_trail2.5",
    "trend_pullback": "bar15_fast34_trail3.5",
    "round_number":   "bar5_break_tgt4.0",
    "impulse_cont":   "bar1_imp1.5_trail2.0",     # HF-scalp control
    "opening_range":  "or30_stop1.5_tgt2.0",      # HF-scalp control
}
# 90-day battery reference (gross c/trade, WF-OOS net c/trade) for the comparison table.
REF_90D = {
    "vol_squeeze":    (+200.6, +104.0),
    "donchian_trend": (+57.4,  -34.9),
    "trend_pullback": (+84.9,  -57.1),
    "round_number":   (+49.5,  -97.7),
    "impulse_cont":   (-9.1,   -94.3),
    "opening_range":  (-23.2,  -86.4),
}
HF_CONTROL = {"impulse_cont", "opening_range"}

STRATEGIES = [strat_squeeze, strat_donchian, strat_pullback, strat_roundnum,
              strat_impulse, strat_orb]

N_CHUNKS = 7
WARMUP_ROWS = 2_000_000    # ~7 days of ticks: covers the deepest lookback (REF=300 x 15min bars)
TAIL_ROWS = 400_000        # ~1.4 days: >> the 240-min max hold, so exits are never truncated
COST_LEVELS = [72.7, 62.0, 40.0, 20.0, 15.0, 10.0]


def make_td(time_ms: np.ndarray, bid: np.ndarray, ask: np.ndarray) -> TickData:
    """Build a TickData from raw arrays - mirrors data_loader.load_ticks exactly."""
    mid = (bid + ask) * 0.5
    spread = ask - bid
    gap = np.empty(len(time_ms), dtype=np.int64)
    gap[0] = 0
    gap[1:] = np.diff(time_ms)
    segment = np.cumsum(gap > GAP_SPLIT_MS).astype(np.int64)
    idx = pd.to_datetime(time_ms, unit="ms")
    df = pd.DataFrame({"bid": bid, "ask": ask, "mid": mid,
                       "spread": spread, "segment": segment}, index=idx)
    return TickData(df, time_ms, bid, ask, mid, spread, segment)


def chunk_plan(n: int, k: int) -> list[tuple[int, int, int, int]]:
    """-> [(load_lo, accept_lo, accept_hi, load_hi)] covering [0, n) exactly once."""
    edges = np.linspace(0, n, k + 1, dtype=np.int64)
    out = []
    for i in range(k):
        a_lo, a_hi = int(edges[i]), int(edges[i + 1])
        l_lo = max(0, a_lo - WARMUP_ROWS)
        l_hi = min(n, a_hi + TAIL_ROWS)
        out.append((l_lo, a_lo, a_hi, l_hi))
    return out


def run_frozen(mod, td: TickData, st, label: str, lo: int, hi: int) -> list[Trade]:
    """Build only the frozen combo's masks and run it. No selection happens here."""
    combos, built = mod.build_all(td)
    try:
        fi = next(i for i, c in enumerate(combos) if c["label"] == label)
    except StopIteration:
        raise SystemExit(f"frozen label {label!r} not found for {mod.NAME}; "
                         f"available: {[c['label'] for c in combos]}")
    lm, sm, atr, cfg = built[fi]
    trades = run_generic(st, lm, sm, atr, cfg, lo, hi)
    del combos, built
    gc.collect()
    return trades


def sweep(gross_c: np.ndarray) -> list[dict]:
    rows = []
    for c in COST_LEVELS:
        usd = (gross_c - c) * (CONTRACT_OZ / 100.0)
        wins, losses = usd[usd > 0], usd[usd < 0]
        gl = -losses.sum()
        rows.append({"cost": c, "net": float(usd.mean()) if len(usd) else 0.0,
                     "win": float((usd > 0).mean()) if len(usd) else 0.0,
                     "pf": float(wins.sum() / gl) if gl > 0 else float("inf")})
    return rows


def norm_p(t: float) -> float:
    return 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(t) / math.sqrt(2.0))))


def main() -> None:
    t_start = time.time()
    pf = pq.ParquetFile(DATA)
    n_total = pf.metadata.num_rows
    print(f"hold-out set: {DATA.name}  {n_total:,} ticks")

    print("reading time/bid/ask ...")
    tbl = pq.read_table(DATA, columns=["time_msc", "bid", "ask"])
    time_all = tbl["time_msc"].to_numpy().astype(np.int64)
    bid_all = tbl["bid"].to_numpy().astype(np.float64)
    ask_all = tbl["ask"].to_numpy().astype(np.float64)
    del tbl
    gc.collect()

    order = np.argsort(time_all, kind="stable")
    if not np.array_equal(order, np.arange(len(time_all))):
        time_all, bid_all, ask_all = time_all[order], bid_all[order], ask_all[order]
    del order
    gc.collect()

    spread_all = ask_all - bid_all
    t0 = pd.to_datetime(time_all[0], unit="ms")
    t1 = pd.to_datetime(time_all[-1], unit="ms")
    med_spread_c = float(np.median(spread_all)) * 100
    print(f"  {t0} -> {t1}   price {bid_all.min():.2f}-{bid_all.max():.2f}   "
          f"median spread {med_spread_c:.1f}c")
    del spread_all
    gc.collect()

    plan = chunk_plan(len(time_all), N_CHUNKS)
    results: dict[str, list[Trade]] = {m.NAME: [] for m in STRATEGIES}
    span_secs = 0.0

    for ci, (l_lo, a_lo, a_hi, l_hi) in enumerate(plan, 1):
        span_secs += (time_all[a_hi - 1] - time_all[a_lo]) / 1000.0
        print(f"\n--- chunk {ci}/{N_CHUNKS}  rows {a_lo:,}-{a_hi:,} "
              f"(loaded {l_lo:,}-{l_hi:,})  "
              f"{pd.to_datetime(time_all[a_lo], unit='ms').date()} -> "
              f"{pd.to_datetime(time_all[a_hi-1], unit='ms').date()}")
        td = make_td(time_all[l_lo:l_hi].copy(),
                     bid_all[l_lo:l_hi].copy(),
                     ask_all[l_lo:l_hi].copy())
        rel_lo = a_lo - l_lo          # accept window, local coords
        rel_hi = a_hi - l_lo
        st = build_static(td)         # built ONCE per chunk, shared by all strategies
        for mod in STRATEGIES:
            tc = time.time()
            tr = run_frozen(mod, td, st, FROZEN[mod.NAME], rel_lo, len(td))
            kept = [t for t in tr if t.entry_i < rel_hi]     # no double-count across seams
            # re-base indices to global so later analysis can locate trades
            for t in kept:
                t.entry_i += l_lo
                t.exit_i += l_lo
            results[mod.NAME].extend(kept)
            print(f"    {mod.NAME:<15} {len(kept):>6} trades  ({time.time()-tc:.0f}s)")
        del td, st
        gc.collect()

    # ---------------- report ----------------
    days = span_secs / 86400.0
    L = ["# XAUUSD SINGLE-SHOT HOLD-OUT — 182-day `_pre` set (never seen before)\n",
         f"Dataset: `{DATA.name}` — **{n_total:,} ticks**, {t0.date()} -> {t1.date()} "
         f"({days:.0f} days of market time), gold **${bid_all.min():.0f}-${bid_all.max():.0f}**. "
         f"Real per-tick bid/ask fills + 3c/side slippage. Median spread **{med_spread_c:.1f}c** "
         f"(vs 62c on the 90-day tuning set — this window is a HARDER cost environment).\n",
         "\n**This is a single-shot test.** Parameters were frozen on the 90-day set and are "
         "inputs here; no grid, no re-selection, no tuning was performed on this data. "
         "Per method-armor the hold-out is now spent.\n",
         "\n## Headline — frozen params on unseen data\n",
         "| strategy | frozen params | n | gross c/trade | net c/trade @ real spread | "
         "win % | PF | Sharpe/trade | t | median hold (min) | max DD $ | total net $ |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]

    summary = {}
    for mod in STRATEGIES:
        name = mod.NAME
        trs = results[name]
        m = compute(trs, span_secs)
        holds = np.array([t.hold_secs for t in trs]) / 60.0 if trs else np.array([0.0])
        t_stat = m.sharpe_per_trade * math.sqrt(m.n_trades) if m.n_trades > 1 else 0.0
        summary[name] = (m, t_stat, float(np.median(holds)))
        L.append(f"| {name} | `{FROZEN[name]}` | {m.n_trades} | {m.gross_exp_price*100:+.1f} | "
                 f"{m.net_exp_cents:+.1f} | {m.win_rate*100:.1f} | {m.profit_factor:.2f} | "
                 f"{m.sharpe_per_trade:+.3f} | {t_stat:+.2f} | {np.median(holds):.0f} | "
                 f"{m.max_drawdown_usd:.0f} | {m.total_net_usd:+.0f} |")

    L.append("\n## Regime test — does the 90-day result survive?\n")
    L.append("| strategy | 90d gross c/trade | **182d hold-out gross c/trade** | "
             "90d WF-OOS net c | **182d net c @ real spread** | gross edge survived? |")
    L.append("|---|---|---|---|---|---|")
    for mod in STRATEGIES:
        name = mod.NAME
        m, _, _ = summary[name]
        g90, n90 = REF_90D[name]
        g_new = m.gross_exp_price * 100
        if g90 > 0 and g_new > 0:
            verdict = f"YES ({g_new/g90*100:.0f}% of 90d)" if g_new >= 0.5 * g90 else f"WEAKENED ({g_new/g90*100:.0f}% of 90d)"
        elif g90 > 0 and g_new <= 0:
            verdict = "**NO — gross edge gone**"
        elif g90 <= 0 and g_new <= 0:
            verdict = "still negative (control confirms)"
        else:
            verdict = "flipped positive (was noise)"
        L.append(f"| {name} | {g90:+.1f} | **{g_new:+.1f}** | {n90:+.1f} | "
                 f"**{m.net_exp_cents:+.1f}** | {verdict} |")

    # monthly regime breakdown for the trend family
    L.append("\n## Monthly breakdown (gross c/trade) — where the regimes bite\n")
    months = pd.to_datetime(time_all[[0, -1]], unit="ms")
    mk = sorted({str(pd.to_datetime(time_all[t.entry_i], unit="ms"))[:7]
                 for name in results for t in results[name]})
    L.append("| strategy | " + " | ".join(mk) + " |")
    L.append("|---" * (len(mk) + 1) + "|")
    for mod in STRATEGIES:
        name = mod.NAME
        by = {}
        for t in results[name]:
            key = str(pd.to_datetime(time_all[t.entry_i], unit="ms"))[:7]
            by.setdefault(key, []).append(t.gross_price * 100)
        cells = []
        for k in mk:
            v = by.get(k)
            cells.append(f"{np.mean(v):+.0f} (n={len(v)})" if v else "-")
        L.append(f"| {name} | " + " | ".join(cells) + " |")

    L.append("\n## Cost sensitivity on the hold-out (frozen trades)\n")
    for mod in STRATEGIES:
        name = mod.NAME
        trs = results[name]
        if not trs:
            continue
        g = np.array([t.gross_price * 100 for t in trs])
        L.append(f"\n**{name}** — break-even all-in cost **{g.mean():+.1f}c**\n")
        L.append("| all-in cost (c) | net c/trade | win % | PF |")
        L.append("|---|---|---|---|")
        for r in sweep(g):
            # r['net'] is already $ per 1.0 lot == cents of gold (1c move on 100oz = $1)
            L.append(f"| {r['cost']:.0f} | {r['net']:+.2f} | {r['win']*100:.1f} | {r['pf']:.2f} |")

    # significance
    L.append("\n## Significance (no multiple-testing penalty needed — 6 pre-registered tests)\n")
    for mod in STRATEGIES:
        name = mod.NAME
        m, t_stat, _ = summary[name]
        p = norm_p(t_stat)
        L.append(f"- **{name}**: net Sharpe/trade {m.sharpe_per_trade:+.3f} over {m.n_trades} "
                 f"trades, t={t_stat:+.2f}, p={p:.3f}"
                 f"{'  <- significant' if p < 0.05 and m.net_exp_cents > 0 else ''}")

    L.append(f"\n## Exit-reason mix\n")
    L.append("| strategy | target % | stop % | trail/flip % | maxhold % | avg hold (min) |")
    L.append("|---|---|---|---|---|---|")
    for mod in STRATEGIES:
        name = mod.NAME
        m, _, _ = summary[name]
        other = 1 - m.pct_target - m.pct_stop - m.pct_maxhold
        L.append(f"| {name} | {m.pct_target*100:.0f} | {m.pct_stop*100:.0f} | "
                 f"{other*100:.0f} | {m.pct_maxhold*100:.0f} | {m.avg_hold_secs/60:.0f} |")

    L.append(f"\n_Runtime {time.time()-t_start:.0f}s. Chunked into {N_CHUNKS} segments with "
             f"{WARMUP_ROWS:,}-row warmup and {TAIL_ROWS:,}-row tail; trades filtered to the "
             f"accept window so none are double-counted or truncated at a seam._\n")

    (OUT / "RESULTS_HOLDOUT_pre.md").write_text("\n".join(L) + "\n")

    rows = []
    for mod in STRATEGIES:
        for t in results[mod.NAME]:
            rows.append({"strategy": mod.NAME, "entry_ms": int(time_all[t.entry_i]),
                         "side": t.side, "gross_c": t.gross_price * 100,
                         "net_c": t.pnl_price * 100, "hold_min": t.hold_secs / 60,
                         "reason": t.reason})
    pd.DataFrame(rows).to_csv(OUT / "holdout_pre_trades.csv", index=False)

    print(f"\nHOLD-OUT done in {time.time()-t_start:.0f}s -> RESULTS_HOLDOUT_pre.md")
    for mod in STRATEGIES:
        m, t_stat, _ = summary[mod.NAME]
        tag = "HF-control" if mod.NAME in HF_CONTROL else "trend"
        print(f"  {mod.NAME:<15} [{tag:<10}] n={m.n_trades:<6} "
              f"gross={m.gross_exp_price*100:+7.1f}c  net={m.net_exp_cents:+7.1f}c  t={t_stat:+.2f}")


if __name__ == "__main__":
    main()
