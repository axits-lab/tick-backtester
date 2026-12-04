"""TEST C -- EURUSD control: run the v0 exhaustion-reversion mechanism that DIED on
gold, on cheap EURUSD (~0.3 pip spread, ~20x cheaper). Clean test of the question:
was reversion killed by the SIGNAL or purely by gold's COST?

EURUSD units (differ from gold!):
- point = 0.0001 (1 pip); prices ~1.15.
- contract 100,000 => $/lot = price_move * 100,000; 1 pip = $10/lot.
- real per-tick spread from data (~0.3 pip) + 0.2 pip/side slippage.

Same harness: IS 70/30 grid -> rolling walk-forward (OOS-only) -> WFC -> cost sweep
(in pips). Also runs the regime-gated variant. Writes RESULTS_eurusd.md.
"""
from __future__ import annotations

import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_ticks, time_split, TickData
from features import build_features, Features
from strategy import Params, entry_signals
from strategy_regime import low_vol_gate
from engine import build_static, run_with_signals, Static, Trade
from metrics import compute, Metrics

DATA = Path(__file__).resolve().parent.parent / "data" / "dukascopy" / "EURUSD_ticks.parquet"
OUT = Path(__file__).resolve().parent

POINT = 0.0001            # 1 pip
CONTRACT = 100_000.0      # 1 pip = $10/std lot
SLIPPAGE = 0.2 * POINT    # 0.2 pip/side
GRID_W = [60, 300]
GRID_N = [50, 200]
GRID_Z = [1.5, 2.0, 2.5, 3.0]
GRID_K = [1.0, 2.0]
MIN_TRADES = 20
N_BLOCKS = 6
TRAIN_BLOCKS = 2
COST_LEVELS_PIPS = [1.0, 0.7, 0.5, 0.3, 0.2, 0.1]


def _span(td, lo, hi):
    return (td.time_ms[hi - 1] - td.time_ms[lo]) / 1000.0


def _cmp(trades, span):
    return compute(trades, span, contract=CONTRACT)


class Combo:
    def __init__(self, w, n, z, k, volpct=None):
        self.p = Params(w_secs=w, n_ticks=n, z_thr=z, atr_k=k, slippage=SLIPPAGE)
        self.volpct = volpct

    def label(self):
        base = f"W{self.p.w_secs}_N{self.p.n_ticks}_z{self.p.z_thr}_k{self.p.atr_k}"
        return base + (f"_vp{self.volpct:.0f}" if self.volpct is not None else "")


def _run(st, f, c, gates, lo, hi):
    lm, sm = entry_signals(f, c.p)
    if c.volpct is not None:
        g = gates[c.volpct]
        lm, sm = lm & g, sm & g
    return run_with_signals(st, lm, sm, f.anchor, f.atr, c.p, lo, hi)


def evaluate(name, td, st, feats, gates, combos):
    n = len(td)
    is_idx, oos_idx = time_split(td, 0.70)
    is_lo, is_hi = 0, int(is_idx[-1]) + 1
    oos_lo, oos_hi = int(oos_idx[0]), n
    is_span, oos_span = _span(td, is_lo, is_hi), _span(td, oos_lo, oos_hi)

    rows = []
    for c in combos:
        f = feats[(c.p.w_secs, c.p.n_ticks)]
        m_is = _cmp(_run(st, f, c, gates, is_lo, is_hi), is_span)
        m_oos = _cmp(_run(st, f, c, gates, oos_lo, oos_hi), oos_span)
        rows.append({"label": c.label(), "is_n": m_is.n_trades, "is_net_usd": m_is.net_exp_usd_lot,
                     "is_gross_pips": m_is.gross_exp_price / POINT, "is_sharpe": m_is.sharpe_per_trade,
                     "oos_n": m_oos.n_trades, "oos_net_usd": m_oos.net_exp_usd_lot,
                     "oos_sharpe": m_oos.sharpe_per_trade})
    wfc = _wfc(rows)

    elig = [r for r in rows if r["is_n"] >= MIN_TRADES] or rows
    best = sorted(elig, key=lambda r: r["is_net_usd"], reverse=True)[0]
    fc = next(c for c in combos if c.label() == best["label"])
    ff = feats[(fc.p.w_secs, fc.p.n_ticks)]
    m_full = _cmp(_run(st, ff, fc, gates, 0, n), _span(td, 0, n))
    m_oos = _cmp(_run(st, ff, fc, gates, oos_lo, oos_hi), oos_span)

    bounds = np.linspace(0, n, N_BLOCKS + 1, dtype=np.int64)
    wf_trades, wf_span, folds = [], 0.0, []
    for i in range(TRAIN_BLOCKS, N_BLOCKS):
        tr_lo, tr_hi = int(bounds[i - TRAIN_BLOCKS]), int(bounds[i])
        te_lo, te_hi = int(bounds[i]), int(bounds[i + 1])
        bc, bnet, bn = None, -1e18, 0
        for c in combos:
            m = _cmp(_run(st, feats[(c.p.w_secs, c.p.n_ticks)], c, gates, tr_lo, tr_hi),
                     _span(td, tr_lo, tr_hi))
            if m.n_trades >= MIN_TRADES and m.net_exp_usd_lot > bnet:
                bc, bnet, bn = c, m.net_exp_usd_lot, m.n_trades
        if bc is None:
            continue
        te = _run(st, feats[(bc.p.w_secs, bc.p.n_ticks)], bc, gates, te_lo, te_hi)
        m_te = _cmp(te, _span(td, te_lo, te_hi))
        wf_trades.extend(te)
        wf_span += _span(td, te_lo, te_hi)
        folds.append({"fold": i - TRAIN_BLOCKS + 1, "train_net": bnet, "train_n": bn,
                      "params": bc.label(), "test_n": m_te.n_trades,
                      "test_net_pips": m_te.net_exp_price / POINT, "test_pf": m_te.profit_factor})
    m_wf = _cmp(wf_trades, wf_span)

    gfull = np.array([t.gross_price for t in _run(st, ff, fc, gates, 0, n)])
    goos = np.array([t.gross_price for t in _run(st, ff, fc, gates, oos_lo, oos_hi)])
    be_full = float(gfull.mean() / POINT) if len(gfull) else 0.0
    be_oos = float(goos.mean() / POINT) if len(goos) else 0.0
    return {"name": name, "frozen": best["label"], "rows": rows, "wfc": wfc,
            "m_full": m_full, "m_oos": m_oos, "m_wf": m_wf, "folds": folds,
            "sweep_full": _sweep(gfull), "sweep_oos": _sweep(goos),
            "be_full": be_full, "be_oos": be_oos, "n_combos": len(combos)}


def _wfc(rows):
    m = [r for r in rows if r["is_n"] >= MIN_TRADES and r["oos_n"] >= MIN_TRADES]
    out = {"n_pts": len(m)}
    if len(m) >= 3:
        a = np.array([r["is_net_usd"] for r in m]); b = np.array([r["oos_net_usd"] for r in m])
        sa = np.array([r["is_sharpe"] for r in m]); sb = np.array([r["oos_sharpe"] for r in m])
        out["rho_net"] = float(np.corrcoef(a, b)[0, 1]) if a.std() and b.std() else float("nan")
        out["rho_sharpe"] = float(np.corrcoef(sa, sb)[0, 1]) if sa.std() and sb.std() else float("nan")
    else:
        out["rho_net"] = out["rho_sharpe"] = float("nan")
    return out


def _sweep(gross):
    rows = []
    for pips in COST_LEVELS_PIPS:
        usd = (gross - pips * POINT) * CONTRACT
        wins, losses = usd[usd > 0], usd[usd < 0]
        gl = -losses.sum()
        rows.append({"pips": pips, "net_pips": float((usd / CONTRACT).mean() / POINT) if len(usd) else 0.0,
                     "net_usd": float(usd.mean()) if len(usd) else 0.0,
                     "win": float((usd > 0).mean()) if len(usd) else 0.0,
                     "pf": float(wins.sum() / gl) if gl > 0 else float("inf"),
                     "total": float(usd.sum())})
    return rows


def _mrow(m: Metrics):
    return {"n": m.n_trades, "net pips/trade": f"{m.net_exp_price/POINT:+.3f}",
            "net $/trade": f"{m.net_exp_usd_lot:+.2f}", "gross pips/trade": f"{m.gross_exp_price/POINT:+.3f}",
            "win%": f"{m.win_rate*100:.1f}", "avg win $": f"{m.avg_win_usd:.1f}",
            "avg loss $": f"{m.avg_loss_usd:.1f}", "PF": f"{m.profit_factor:.2f}",
            "Sharpe/trade": f"{m.sharpe_per_trade:.3f}", "Sharpe ann": f"{m.sharpe_annual:.2f}",
            "maxDD $": f"{m.max_drawdown_usd:.0f}", "total net $": f"{m.total_net_usd:.0f}",
            "avg hold s": f"{m.avg_hold_secs:.0f}",
            "tgt/stop/hold%": f"{m.pct_target*100:.0f}/{m.pct_stop*100:.0f}/{m.pct_maxhold*100:.0f}"}


def _sweep_tbl(rows):
    out = ["| all-in cost (pips) | net pips/trade | net $/trade | win % | PF | total net $ |",
           "|---|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['pips']:.1f} | {r['net_pips']:+.3f} | {r['net_usd']:+.2f} | "
                   f"{r['win']*100:.1f} | {r['pf']:.2f} | {r['total']:+.0f} |")
    return out


def main():
    t0 = time.time()
    td = load_ticks(DATA)
    n = len(td)
    st = build_static(td)
    print(f"loaded {n:,} EURUSD ticks, {_span(td,0,n)/86400:.1f}d, "
          f"spread median {np.median(td.spread)/POINT:.2f} pips, price {td.mid[0]:.5f}")

    feats: dict = {}
    for w, nn in itertools.product(GRID_W, GRID_N):
        feats[(w, nn)] = build_features(td, w, nn)
    gates = {30.0: low_vol_gate(td, 30.0), 50.0: low_vol_gate(td, 50.0)}

    v0 = [Combo(w, n_, z, k) for w, n_, z, k in itertools.product(GRID_W, GRID_N, GRID_Z, GRID_K)]
    gated = [Combo(w, n_, z, k, vp) for w, n_, z, k, vp
             in itertools.product(GRID_W, GRID_N, [2.0, 2.5], [2.0], [30.0, 50.0])]

    print("evaluating v0 (ungated) ...")
    s_v0 = evaluate("v0_reversion", td, st, feats, gates, v0)
    print(f"  frozen {s_v0['frozen']} full net_pips={s_v0['m_full'].net_exp_price/POINT:+.3f} "
          f"gross_pips={s_v0['m_full'].gross_exp_price/POINT:+.3f} WFC={s_v0['wfc']['rho_net']:.2f}")
    print("evaluating regime-gated ...")
    s_rg = evaluate("regime_gated", td, st, feats, gates, gated)
    print(f"  frozen {s_rg['frozen']} full net_pips={s_rg['m_full'].net_exp_price/POINT:+.3f} "
          f"gross_pips={s_rg['m_full'].gross_exp_price/POINT:+.3f} WFC={s_rg['wfc']['rho_net']:.2f}")

    pd.DataFrame(s_v0["rows"] + s_rg["rows"]).to_csv(OUT / "trials_eurusd.csv", index=False)
    _write(td, s_v0, s_rg, time.time() - t0)
    print(f"done {time.time()-t0:.0f}s -> {OUT/'RESULTS_eurusd.md'}")


def _write(td, s_v0, s_rg, runtime):
    n = len(td)
    real_spread = float(np.median(td.spread) / POINT)
    L = ["# EURUSD Exhaustion-Reversion — CONTROL TEST (v0 mechanism that died on gold)\n",
         f"Same v0 exhaustion-reversion + cost engine, on **{n:,} EURUSD ticks / "
         f"{_span(td,0,n)/86400:.0f} days**, real per-tick spread (**median {real_spread:.2f} pips** "
         f"= ${real_spread*10:.1f}/lot round-trip) + 0.2 pip/side slippage. FX units: point 0.0001, "
         f"1 pip = $10/std lot (contract 100,000). Cost is ~20x cheaper than gold's 62 pips.\n",
         "\n## THE CONTROL QUESTION\n",
         "Gold reversion had a near-zero GROSS edge (~7 pips vs 62-pip cost). Was reversion "
         "killed by the SIGNAL or purely by COST? If reversion has real signal, it should show "
         "a positive GROSS edge and net-positive results at EURUSD's cheap spread.\n"]

    for tag, s in [("v0 (UNGATED) — the direct control", s_v0),
                   ("Regime-gated variant (calm-only)", s_rg)]:
        mf, mo, mw = _mrow(s["m_full"]), _mrow(s["m_oos"]), _mrow(s["m_wf"])
        L.append(f"\n## {tag}\n")
        L.append(f"Frozen params (best IS 70/30): **{s['frozen']}**; trials {s['n_combos']}.\n")
        L.append("| Metric | FULL | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |")
        L.append("|---|---|---|---|")
        for k in mf:
            L.append(f"| {k} | {mf[k]} | {mo[k]} | {mw[k]} |")
        L.append(f"\n**WFC(net) rho = {s['wfc']['rho_net']:.2f}** (params compared "
                 f"{s['wfc']['n_pts']}), WFC(Sharpe) rho = {s['wfc']['rho_sharpe']:.2f}.\n")
        L.append("Walk-forward folds:\n")
        L.append("| fold | train net$/trade | train n | picked | test n | test net pips | test PF |")
        L.append("|---|---|---|---|---|---|---|")
        for r in s["folds"]:
            L.append(f"| {r['fold']} | {r['train_net']:.2f} | {r['train_n']} | {r['params']} | "
                     f"{r['test_n']} | {r['test_net_pips']:+.3f} | {r['test_pf']:.2f} |")
        L.append("\nCost sensitivity (frozen trades), FULL:\n")
        L += _sweep_tbl(s["sweep_full"])
        L.append("\nOOS:\n")
        L += _sweep_tbl(s["sweep_oos"])
        L.append(f"\n**Break-even all-in cost:** FULL **{s['be_full']:+.3f} pips**, "
                 f"OOS **{s['be_oos']:+.3f} pips**.\n")

    L.append("\n## VERDICT — signal or cost?\n")
    L.append(_verdict(s_v0, real_spread))
    L.append(f"\n_Runtime {runtime:.0f}s._\n")
    (OUT / "RESULTS_eurusd.md").write_text("\n".join(L) + "\n")


def _verdict(s, real_spread):
    gross = s["m_full"].gross_exp_price / POINT
    net_wf = s["m_wf"].net_exp_price / POINT
    v = []
    if gross <= 0.2:
        v.append(f"- **Gross edge is ~0 ({gross:+.2f} pips/trade)** even before cost. Reversion has "
                 "NO real signal on EURUSD either — it was killed by the SIGNAL, not only by cost. "
                 "Cheap execution does not resurrect a signal that is not there.")
    else:
        v.append(f"- **Gross edge is positive ({gross:+.2f} pips/trade)** -> reversion DOES carry "
                 "signal; on gold it was buried by the 62-pip cost. At EURUSD's cheap spread it has "
                 "room to work.")
    if net_wf > 0:
        v.append(f"- Net-of-real-cost walk-forward is POSITIVE ({net_wf:+.3f} pips/trade) — the "
                 "cheap spread lets the edge survive. (Still ONE month, one regime -> hypothesis.)")
    else:
        v.append(f"- Net-of-real-cost walk-forward is NEGATIVE ({net_wf:+.3f} pips/trade): even at "
                 f"~{real_spread:.1f}-pip cost the signal does not clear friction out of sample.")
    if s["wfc"]["rho_net"] < 0.2:
        v.append(f"- WFC rho = {s['wfc']['rho_net']:.2f} ~ 0 -> parameter surface is noise "
                 "(overfit); no stable structure, same signature as gold.")
    else:
        v.append(f"- WFC rho = {s['wfc']['rho_net']:.2f} -> some stable structure across halves "
                 "(unlike gold's ~0) — worth more data.")
    v.append("- **Direct gold comparison:** gold v0 = gross ~+7 pips, break-even ~7 pips, "
             "net -65 pips at 62-pip cost, WFC ~0. See numbers above for EURUSD.")
    return "\n".join(v)


if __name__ == "__main__":
    main()
