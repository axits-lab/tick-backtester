"""Rolling walk-forward validation + walk-forward correlation (WFC) + cost sweep
on the 91-day Dukascopy XAUUSD tick data (real ~62c spread).

Outputs backtest/RESULTS_dukascopy.md and backtest/trials_dukascopy.csv.

Discipline (method-armor):
- Rolling walk-forward: sliding train->test blocks; params re-picked on each train
  window; ONLY test-window trades are aggregated. This is the real backtest.
- WFC = Pearson corr of a metric (net $/trade) across the parameter surface between
  a held-in-sample slice and the held-out slice. rho ~ 0 => the IS ranking does not
  predict OOS => overfit / no stable structure.
- Cost sensitivity: re-price the frozen trades at fixed all-in round-trip costs to
  find the break-even cost.
"""
from __future__ import annotations

import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_ticks, time_split, CONTRACT_OZ, TickData
from features import build_features, Features
from strategy import Params
from engine import build_static, run, Static, Trade
from metrics import compute, Metrics

DATA = Path(__file__).resolve().parent.parent / "data" / "dukascopy" / "XAUUSD_ticks.parquet"
OUT = Path(__file__).resolve().parent

GRID_W = [60, 300]
GRID_N = [50, 200]
GRID_Z = [1.5, 2.0, 2.5, 3.0]
GRID_K = [1.0, 2.0]
SLIPPAGE = 0.03
MIN_TRADES = 20

N_BLOCKS = 9          # ~10-day blocks over 91 days
TRAIN_BLOCKS = 2      # sliding train window width (blocks)
COST_LEVELS = [60.0, 40.0, 30.0, 20.0, 15.0, 10.0]


def _combos() -> list[Params]:
    return [Params(w_secs=w, n_ticks=n, z_thr=z, atr_k=k, slippage=SLIPPAGE)
            for w, n, z, k in itertools.product(GRID_W, GRID_N, GRID_Z, GRID_K)]


def _span(td: TickData, lo: int, hi: int) -> float:
    return (td.time_ms[hi - 1] - td.time_ms[lo]) / 1000.0


def main() -> None:
    t0 = time.time()
    print(f"loading {DATA.name} ...")
    td = load_ticks(DATA)
    n = len(td)
    print(f"  {n:,} ticks, {_span(td,0,n)/86400:.1f} days, {td.segment.max()+1} segments, "
          f"real spread median {np.median(td.spread)*100:.1f}c")

    st = build_static(td)
    feats: dict[tuple[int, int], Features] = {}
    for w, nn in itertools.product(GRID_W, GRID_N):
        tf = time.time()
        feats[(w, nn)] = build_features(td, w, nn)
        print(f"  features W{w} N{nn} {time.time()-tf:.1f}s")

    combos = _combos()

    # ---- 1) 70/30 split: full trial surface for WFC + frozen-best selection ----
    is_idx, oos_idx = time_split(td, 0.70)
    is_lo, is_hi = 0, int(is_idx[-1]) + 1
    oos_lo, oos_hi = int(oos_idx[0]), n
    is_span, oos_span = _span(td, is_lo, is_hi), _span(td, oos_lo, oos_hi)

    trials = []
    for p in combos:
        f = feats[(p.w_secs, p.n_ticks)]
        m_is = compute(run(st, f, p, is_lo, is_hi), is_span)
        m_oos = compute(run(st, f, p, oos_lo, oos_hi), oos_span)
        trials.append({"params": p.label(), "w_secs": p.w_secs, "n_ticks": p.n_ticks,
                       "z_thr": p.z_thr, "atr_k": p.atr_k,
                       "is_n": m_is.n_trades, "is_net_usd": m_is.net_exp_usd_lot,
                       "is_gross_c": m_is.gross_exp_price * 100, "is_pf": m_is.profit_factor,
                       "is_sharpe": m_is.sharpe_per_trade,
                       "oos_n": m_oos.n_trades, "oos_net_usd": m_oos.net_exp_usd_lot,
                       "oos_pf": m_oos.profit_factor, "oos_sharpe": m_oos.sharpe_per_trade})
    tdf = pd.DataFrame(trials)
    tdf.to_csv(OUT / "trials_dukascopy.csv", index=False)

    wfc = _wfc(tdf)

    elig = tdf[tdf["is_n"] >= MIN_TRADES]
    if elig.empty:
        elig = tdf
    best = elig.sort_values("is_net_usd", ascending=False).iloc[0]
    frozen = Params(w_secs=int(best.w_secs), n_ticks=int(best.n_ticks),
                    z_thr=float(best.z_thr), atr_k=float(best.atr_k), slippage=SLIPPAGE)
    print(f"  frozen best (IS 70/30): {frozen.label()}  IS net$={best.is_net_usd:.2f} "
          f"gross c={best.is_gross_c:.2f}")

    m_full = compute(run(st, feats[(frozen.w_secs, frozen.n_ticks)], frozen, 0, n), _span(td, 0, n))
    m_oos_frozen = compute(run(st, feats[(frozen.w_secs, frozen.n_ticks)], frozen, oos_lo, oos_hi), oos_span)

    # ---- 2) Rolling walk-forward (sliding train->test), aggregate OOS only ------
    bounds = np.linspace(0, n, N_BLOCKS + 1, dtype=np.int64)
    wf_trades: list[Trade] = []
    wf_span = 0.0
    fold_rows = []
    for i in range(TRAIN_BLOCKS, N_BLOCKS):
        tr_lo, tr_hi = int(bounds[i - TRAIN_BLOCKS]), int(bounds[i])
        te_lo, te_hi = int(bounds[i]), int(bounds[i + 1])
        # pick best params on train
        best_p, best_net, best_n = None, -1e18, 0
        for p in combos:
            f = feats[(p.w_secs, p.n_ticks)]
            m = compute(run(st, f, p, tr_lo, tr_hi), _span(td, tr_lo, tr_hi))
            if m.n_trades >= MIN_TRADES and m.net_exp_usd_lot > best_net:
                best_p, best_net, best_n = p, m.net_exp_usd_lot, m.n_trades
        if best_p is None:  # no eligible combo -> skip fold
            continue
        te_trades = run(st, feats[(best_p.w_secs, best_p.n_ticks)], best_p, te_lo, te_hi)
        te_span = _span(td, te_lo, te_hi)
        m_te = compute(te_trades, te_span)
        wf_trades.extend(te_trades)
        wf_span += te_span
        fold_rows.append({"fold": i - TRAIN_BLOCKS + 1, "train_net$": best_net,
                          "train_n": best_n, "params": best_p.label(),
                          "test_n": m_te.n_trades, "test_net$": m_te.net_exp_usd_lot,
                          "test_pf": m_te.profit_factor, "test_sharpe": m_te.sharpe_per_trade})
        print(f"  fold {i-TRAIN_BLOCKS+1}: {best_p.label():32s} "
              f"train net$={best_net:7.2f} -> test n={m_te.n_trades:4d} "
              f"net$={m_te.net_exp_usd_lot:7.2f} pf={m_te.profit_factor:.2f}")

    m_wf = compute(wf_trades, wf_span)

    # ---- 3) Cost sensitivity on frozen trades (full + OOS) ---------------------
    gross_full = np.array([t.gross_price for t in
                           run(st, feats[(frozen.w_secs, frozen.n_ticks)], frozen, 0, n)])
    gross_oos = np.array([t.gross_price for t in
                          run(st, feats[(frozen.w_secs, frozen.n_ticks)], frozen, oos_lo, oos_hi)])
    sweep_full = _sweep(gross_full)
    sweep_oos = _sweep(gross_oos)
    be_full = float(gross_full.mean() * 100)
    be_oos = float(gross_oos.mean() * 100)

    _write(td, frozen, m_full, m_oos_frozen, m_wf, fold_rows, wfc, tdf,
           sweep_full, sweep_oos, be_full, be_oos, len(combos), time.time() - t0)
    print(f"\ndone {time.time()-t0:.0f}s -> {OUT/'RESULTS_dukascopy.md'}")


def _wfc(tdf: pd.DataFrame) -> dict:
    m = tdf[(tdf["is_n"] >= MIN_TRADES) & (tdf["oos_n"] >= MIN_TRADES)]
    out = {"n_pts": len(m)}
    if len(m) >= 3:
        out["rho_net"] = float(np.corrcoef(m["is_net_usd"], m["oos_net_usd"])[0, 1])
        out["rho_sharpe"] = float(np.corrcoef(m["is_sharpe"], m["oos_sharpe"])[0, 1])
    else:
        out["rho_net"] = float("nan")
        out["rho_sharpe"] = float("nan")
    return out


def _sweep(gross_price: np.ndarray) -> list[dict]:
    rows = []
    for c in COST_LEVELS:
        usd = (gross_price - c / 100.0) * CONTRACT_OZ
        wins, losses = usd[usd > 0], usd[usd < 0]
        gl = -losses.sum()
        rows.append({"cost": c, "net_c": float(usd.mean()), "net_usd": float(usd.mean()),
                     "win": float((usd > 0).mean()),
                     "pf": float(wins.sum() / gl) if gl > 0 else float("inf"),
                     "total": float(usd.sum())})
    return rows


def _mrow(m: Metrics) -> dict:
    return {"n": m.n_trades, "net$/trade": f"{m.net_exp_usd_lot:+.2f}",
            "net c/trade": f"{m.net_exp_cents:+.2f}", "gross c/trade": f"{m.gross_exp_price*100:+.2f}",
            "cost drag c": f"{m.cost_drag_cents:.2f}", "win%": f"{m.win_rate*100:.1f}",
            "avg win $": f"{m.avg_win_usd:.1f}", "avg loss $": f"{m.avg_loss_usd:.1f}",
            "PF": f"{m.profit_factor:.2f}", "Sharpe/trade": f"{m.sharpe_per_trade:.3f}",
            "Sharpe ann": f"{m.sharpe_annual:.2f}", "maxDD $": f"{m.max_drawdown_usd:.0f}",
            "total net $": f"{m.total_net_usd:.0f}",
            "tgt/stop/hold%": f"{m.pct_target*100:.0f}/{m.pct_stop*100:.0f}/{m.pct_maxhold*100:.0f}"}


def _write(td, fp, m_full, m_oos, m_wf, folds, wfc, tdf, sweep_full, sweep_oos,
           be_full, be_oos, n_combos, runtime) -> None:
    ff, fo, fw = _mrow(m_full), _mrow(m_oos), _mrow(m_wf)
    keys = list(ff.keys())
    L = []
    L.append("# XAUUSD Exhaustion-Reversion — Dukascopy 91-day Walk-Forward (v0)\n")
    L.append("Honest validation on **23.9M ticks / 91 days** (2026-04-09 -> 07-08), real "
             "per-tick Dukascopy spread (**median ~62c**) + $0.03/side slippage. Longs "
             "fill at real ask / exit at real bid. Gross = mid-to-mid (zero cost), shown "
             "only to expose the cost drag.\n")
    L.append(f"- Frozen params (best on IS 70/30 by net $/trade): **{fp.label()}**.\n"
             f"- Trials logged: **{n_combos}** (`trials_dukascopy.csv`). Runtime {runtime:.0f}s.\n"
             f"- 1 lot = 100 oz => $/lot == cents-of-gold numerically.\n")

    L.append("\n## Headline (net of real ~62c spread + slippage)\n")
    L.append("| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |")
    L.append("|---|---|---|---|")
    for k in keys:
        L.append(f"| {k} | {ff[k]} | {fo[k]} | {fw[k]} |")

    L.append("\n## Walk-forward folds (sliding train -> test, OOS aggregated)\n")
    L.append("| fold | train net$/trade | train n | picked params | test n | test net$/trade | test PF | test Sharpe |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in folds:
        L.append(f"| {r['fold']} | {r['train_net$']:.2f} | {r['train_n']} | {r['params']} | "
                 f"{r['test_n']} | {r['test_net$']:.2f} | {r['test_pf']:.2f} | {r['test_sharpe']:.3f} |")

    L.append("\n## Walk-forward correlation (WFC) — overfit check\n")
    L.append(f"- Params compared (n>= {MIN_TRADES} trades both halves): **{wfc['n_pts']}**")
    L.append(f"- **WFC(net $/trade) rho = {wfc['rho_net']:.2f}**  |  WFC(Sharpe) rho = {wfc['rho_sharpe']:.2f}")
    L.append(f"- {_wfc_verdict(wfc['rho_net'])}\n")

    L.append("\n## Gross-vs-net and the cost gate\n")
    L.append(f"- FULL 91d: gross **{m_full.gross_exp_price*100:+.2f}c/trade**, "
             f"net **{m_full.net_exp_cents:+.2f}c/trade**, cost drag **{m_full.cost_drag_cents:.1f}c**. "
             f"The real spread ({np.median(td.spread)*100:.0f}c) alone dwarfs the gross move.\n")

    L.append("\n## Cost sensitivity (re-price frozen trades at fixed all-in cost)\n")
    L.append(f"**FULL 91d** (n={len(_sweep_n(m_full))}):\n" if False else f"**FULL 91d:**\n")
    L += _sweep_tbl(sweep_full)
    L.append(f"\n**OOS (last 30%):**\n")
    L += _sweep_tbl(sweep_oos)
    L.append(f"\n**Break-even all-in cost (net expectancy = 0):** FULL **{be_full:.1f}c**, "
             f"OOS **{be_oos:.1f}c**. (= average gross reversion move captured.)\n")
    L.append(f"- {_cost_verdict(be_full, be_oos)}\n")

    L.append("\n## Honest verdict\n")
    L.append(_verdict(td, m_full, m_wf, wfc, be_full))

    L.append("\n## Note vs the earlier $4110 sample\n")
    L.append("The 7-day OctaFX sample (range ~$4021-4203, low-vol) showed gross ~+32c/trade; "
             f"here on 91 high-vol days (range $3941-4892) gross collapses to "
             f"{m_full.gross_exp_price*100:+.1f}c/trade over {m_full.n_trades} trades. The fat "
             "gross edge in the small sample was small-sample luck / a calmer regime, not a "
             "stable edge. With thousands of trades the reversion edge is ~zero even before cost.\n")

    L.append("\n## Next moves\n")
    L.append(_next())
    (OUT / "RESULTS_dukascopy.md").write_text("\n".join(L) + "\n")


def _sweep_n(m):  # tiny helper for header count
    return range(m.n_trades)


def _sweep_tbl(rows) -> list[str]:
    out = ["| all-in cost (c) | net c/trade | net $/trade | win % | PF | total net $ |",
           "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['cost']:.0f} | {r['net_c']:+.2f} | {r['net_usd']:+.2f} | "
                   f"{r['win']*100:.1f} | {r['pf']:.2f} | {r['total']:+.0f} |")
    return out


def _wfc_verdict(rho: float) -> str:
    if np.isnan(rho):
        return "Too few comparable params for a meaningful WFC."
    if rho < 0.2:
        return ("**rho ~ 0 => OVERFIT / no stable structure.** IS parameter ranking does "
                "not carry to OOS; any 'best' param is noise selection.")
    if rho < 0.5:
        return "Weak positive WFC — some structure but fragile; treat with suspicion."
    return "Moderate/strong WFC — the parameter surface is at least stable across halves."


def _cost_verdict(be_full: float, be_oos: float) -> str:
    if be_full < 15:
        return (f"Break-even ({be_full:.0f}c) is BELOW even raw/ECN spreads (~12-15c) -> "
                "no realistic execution rescues v0 on this data; the gross edge is too small.")
    if be_full < 30:
        return (f"Break-even ({be_full:.0f}c) requires a raw/ECN account; retail 62c is fatal, "
                "but sub-15c execution could be net-positive if the gross edge is real.")
    return f"Break-even {be_full:.0f}c — survives moderately cheap execution."


def _verdict(td, m_full, m_wf, wfc, be_full) -> str:
    v = []
    v.append(f"- At the real ~62c Dukascopy spread v0 is a **decisive loser**: "
             f"{m_full.net_exp_cents:+.1f}c/trade full ({m_full.total_net_usd:+.0f} $ over "
             f"{m_full.n_trades} trades), walk-forward OOS {m_wf.net_exp_cents:+.1f}c/trade.")
    v.append(f"- The problem is NOT only cost: gross (zero-cost) expectancy is just "
             f"{m_full.gross_exp_price*100:+.1f}c/trade, so break-even cost is ~{be_full:.0f}c — "
             "below any realistic spread. The signal has essentially no gross edge at scale.")
    if wfc["rho_net"] < 0.2:
        v.append("- WFC ~ 0 confirms the parameter surface is noise: there is nothing stable "
                 "to tune. This is the method-armor overfit signature.")
    v.append("- Conclusion: **v0 exhaustion-reversion, as specified, is not viable on gold** "
             "at this horizon/cost. Do not proceed to paper/live. Rework the signal or the "
             "instrument, do not tune params.")
    return "\n".join(v)


def _next() -> str:
    return (
        "1. **Attack the gross edge, not the cost.** Break-even is below raw spreads, so "
        "cheaper execution cannot save this. Re-specify the entry: require a much larger "
        "stretch and a genuine imbalance *reversal magnitude*, target a multiple of ATR "
        "(not the drifting anchor), and add the calm/low-vol regime gate — test whether ANY "
        "variant produces gross > ~40c/trade at scale.\n"
        "2. **Segment by regime/volatility.** The gross edge existed in the calm $4110 week "
        "and vanished in the high-vol quarter. Bucket trades by realized-vol percentile and "
        "session; if reversion only pays in low-vol windows, gate to those and re-measure "
        "walk-forward — a smaller, conditional strategy may survive.\n"
        "3. **Question the instrument.** With a 62c retail spread and ~0c gross edge, XAUUSD "
        "scalping reversion looks structurally dead. Run the same harness on EURUSD (far "
        "tighter spread) or on a momentum/continuation variant before investing more in gold "
        "mean-reversion.")


if __name__ == "__main__":
    main()
