"""TEST B -- regime-gated exhaustion-reversion walk-forward (Dukascopy 91d).

v0 reversion + a LOW-volatility gate (only fade in calm windows). 5 free params
(W, N, z, k, vol_pct). Same discipline: real ~62c spread + 3c/side slippage, IS
grid, rolling walk-forward, WFC, cost sweep. Writes RESULTS_regime_reversion.md.
"""
from __future__ import annotations

import itertools
import time
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_ticks, time_split, CONTRACT_OZ, TickData
from features import build_features, Features
from strategy import Params, entry_signals
from strategy_regime import low_vol_gate
from engine import build_static, run_with_signals, Static, Trade
from metrics import compute, Metrics

DATA = Path(__file__).resolve().parent.parent / "data" / "dukascopy" / "XAUUSD_ticks.parquet"
OUT = Path(__file__).resolve().parent

GRID_W = [60, 300]
GRID_N = [50, 200]
GRID_Z = [2.0, 2.5]
GRID_K = [2.0]
GRID_VOLPCT = [30.0, 50.0]
SLIPPAGE = 0.03
MIN_TRADES = 20
N_BLOCKS = 9
TRAIN_BLOCKS = 2
COST_LEVELS = [60.0, 40.0, 30.0, 20.0, 15.0, 10.0]


class Combo:
    def __init__(self, w, n, z, k, volpct):
        self.p = Params(w_secs=w, n_ticks=n, z_thr=z, atr_k=k, slippage=SLIPPAGE)
        self.volpct = volpct

    def label(self) -> str:
        return f"{self.p.label()}_vp{self.volpct:.0f}"


def _combos() -> list[Combo]:
    return [Combo(w, n, z, k, vp) for w, n, z, k, vp
            in itertools.product(GRID_W, GRID_N, GRID_Z, GRID_K, GRID_VOLPCT)]


def _span(td: TickData, lo: int, hi: int) -> float:
    return (td.time_ms[hi - 1] - td.time_ms[lo]) / 1000.0


def _run(st: Static, f: Features, gate: np.ndarray, c: Combo, lo: int, hi: int) -> list[Trade]:
    long_sig, short_sig = entry_signals(f, c.p)
    return run_with_signals(st, long_sig & gate, short_sig & gate, f.anchor, f.atr, c.p, lo, hi)


def main() -> None:
    t0 = time.time()
    td = load_ticks(DATA)
    n = len(td)
    print(f"loaded {n:,} ticks, spread {np.median(td.spread)*100:.0f}c")
    st = build_static(td)

    feats: dict[tuple[int, int], Features] = {}
    for w, nn in itertools.product(GRID_W, GRID_N):
        feats[(w, nn)] = build_features(td, w, nn)
    gates: dict[float, np.ndarray] = {}
    for vp in GRID_VOLPCT:
        gates[vp] = low_vol_gate(td, vp)
        print(f"  gate vp{vp:.0f}: {gates[vp].mean()*100:.1f}% of ticks pass (calm)")

    combos = _combos()
    is_idx, oos_idx = time_split(td, 0.70)
    is_lo, is_hi = 0, int(is_idx[-1]) + 1
    oos_lo, oos_hi = int(oos_idx[0]), n
    is_span, oos_span = _span(td, is_lo, is_hi), _span(td, oos_lo, oos_hi)

    trials = []
    for c in combos:
        f = feats[(c.p.w_secs, c.p.n_ticks)]
        g = gates[c.volpct]
        m_is = compute(_run(st, f, g, c, is_lo, is_hi), is_span)
        m_oos = compute(_run(st, f, g, c, oos_lo, oos_hi), oos_span)
        trials.append({"params": c.label(), "w": c.p.w_secs, "n": c.p.n_ticks, "z": c.p.z_thr,
                       "k": c.p.atr_k, "volpct": c.volpct,
                       "is_n": m_is.n_trades, "is_net_usd": m_is.net_exp_usd_lot,
                       "is_gross_c": m_is.gross_exp_price * 100, "is_pf": m_is.profit_factor,
                       "is_sharpe": m_is.sharpe_per_trade,
                       "oos_n": m_oos.n_trades, "oos_net_usd": m_oos.net_exp_usd_lot,
                       "oos_pf": m_oos.profit_factor, "oos_sharpe": m_oos.sharpe_per_trade})
        print(f"  {c.label():40s} IS n={m_is.n_trades:5d} net$={m_is.net_exp_usd_lot:8.2f} "
              f"gross_c={m_is.gross_exp_price*100:7.2f} PF={m_is.profit_factor:.2f}")
    tdf = pd.DataFrame(trials)
    tdf.to_csv(OUT / "trials_regime.csv", index=False)
    wfc = _wfc(tdf)

    elig = tdf[tdf["is_n"] >= MIN_TRADES]
    if elig.empty:
        elig = tdf
    best = elig.sort_values("is_net_usd", ascending=False).iloc[0]
    fc = Combo(int(best.w), int(best.n), float(best.z), float(best.k), float(best.volpct))
    print(f"frozen best IS: {fc.label()} net$={best.is_net_usd:.2f} gross_c={best.is_gross_c:.2f}")

    ff = feats[(fc.p.w_secs, fc.p.n_ticks)]
    fg = gates[fc.volpct]
    m_full = compute(_run(st, ff, fg, fc, 0, n), _span(td, 0, n))
    m_oos = compute(_run(st, ff, fg, fc, oos_lo, oos_hi), oos_span)

    bounds = np.linspace(0, n, N_BLOCKS + 1, dtype=np.int64)
    wf_trades: list[Trade] = []
    wf_span = 0.0
    folds = []
    for i in range(TRAIN_BLOCKS, N_BLOCKS):
        tr_lo, tr_hi = int(bounds[i - TRAIN_BLOCKS]), int(bounds[i])
        te_lo, te_hi = int(bounds[i]), int(bounds[i + 1])
        bc, bnet, bn = None, -1e18, 0
        for c in combos:
            m = compute(_run(st, feats[(c.p.w_secs, c.p.n_ticks)], gates[c.volpct], c, tr_lo, tr_hi),
                        _span(td, tr_lo, tr_hi))
            if m.n_trades >= MIN_TRADES and m.net_exp_usd_lot > bnet:
                bc, bnet, bn = c, m.net_exp_usd_lot, m.n_trades
        if bc is None:
            continue
        te = _run(st, feats[(bc.p.w_secs, bc.p.n_ticks)], gates[bc.volpct], bc, te_lo, te_hi)
        m_te = compute(te, _span(td, te_lo, te_hi))
        wf_trades.extend(te)
        wf_span += _span(td, te_lo, te_hi)
        folds.append({"fold": i - TRAIN_BLOCKS + 1, "train_net": bnet, "train_n": bn,
                      "params": bc.label(), "test_n": m_te.n_trades,
                      "test_net": m_te.net_exp_usd_lot, "test_pf": m_te.profit_factor,
                      "test_sharpe": m_te.sharpe_per_trade})
        print(f"  fold {i-TRAIN_BLOCKS+1}: {bc.label():36s} train net$={bnet:7.2f} "
              f"-> test n={m_te.n_trades:4d} net$={m_te.net_exp_usd_lot:8.2f} pf={m_te.profit_factor:.2f}")
    m_wf = compute(wf_trades, wf_span)

    gfull = np.array([t.gross_price for t in _run(st, ff, fg, fc, 0, n)])
    goos = np.array([t.gross_price for t in _run(st, ff, fg, fc, oos_lo, oos_hi)])
    be_full = float(gfull.mean() * 100) if len(gfull) else 0.0
    be_oos = float(goos.mean() * 100) if len(goos) else 0.0

    # ungated baseline (same frozen v0 params, no gate) for comparison
    lb, sb = entry_signals(ff, fc.p)
    m_ungated = compute(run_with_signals(st, lb, sb, ff.anchor, ff.atr, fc.p, 0, n), _span(td, 0, n))

    _write(td, fc, m_full, m_oos, m_wf, m_ungated, folds, wfc, _sweep(gfull), _sweep(goos),
           be_full, be_oos, len(combos), gates, time.time() - t0)
    print(f"done {time.time()-t0:.0f}s -> {OUT/'RESULTS_regime_reversion.md'}")


def _wfc(tdf) -> dict:
    m = tdf[(tdf["is_n"] >= MIN_TRADES) & (tdf["oos_n"] >= MIN_TRADES)]
    out = {"n_pts": len(m)}
    if len(m) >= 3:
        out["rho_net"] = float(np.corrcoef(m["is_net_usd"], m["oos_net_usd"])[0, 1])
        out["rho_sharpe"] = float(np.corrcoef(m["is_sharpe"], m["oos_sharpe"])[0, 1])
    else:
        out["rho_net"] = out["rho_sharpe"] = float("nan")
    return out


def _sweep(gross: np.ndarray) -> list[dict]:
    rows = []
    for c in COST_LEVELS:
        usd = (gross - c / 100.0) * CONTRACT_OZ
        wins, losses = usd[usd > 0], usd[usd < 0]
        gl = -losses.sum()
        rows.append({"cost": c, "net": float(usd.mean()) if len(usd) else 0.0,
                     "win": float((usd > 0).mean()) if len(usd) else 0.0,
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


def _sweep_tbl(rows) -> list[str]:
    out = ["| all-in cost (c) | net c/trade | win % | PF | total net $ |",
           "|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['cost']:.0f} | {r['net']:+.2f} | {r['win']*100:.1f} | "
                   f"{r['pf']:.2f} | {r['total']:+.0f} |")
    return out


def _write(td, fc, m_full, m_oos, m_wf, m_ung, folds, wfc, sf, so, be_full, be_oos,
           n_combos, gates, runtime) -> None:
    ff, fo, fw, fu = _mrow(m_full), _mrow(m_oos), _mrow(m_wf), _mrow(m_ung)
    gate_pass = np.mean([g.mean() for g in gates.values()]) * 100
    L = []
    L.append("# XAUUSD Regime-Gated Reversion — 91-day Walk-Forward (TEST B)\n")
    L.append("v0 exhaustion-reversion + a LOW-volatility gate (only fade when the last "
             "completed 1-min ATR is in a low trailing percentile). Real ~62c per-tick "
             "spread + 3c/side slippage. Gross = mid-to-mid (zero cost).\n")
    L.append(f"- Frozen params (best IS 70/30): **{fc.label()}** (5 free params incl. vol_pct).\n"
             f"- Trials logged: **{n_combos}** (`trials_regime.csv`). Runtime {runtime:.0f}s.\n")
    L.append("\n## Does the calm gate help? (frozen params, FULL 91d)\n")
    L.append("| Metric | UNGATED v0 | REGIME-GATED |")
    L.append("|---|---|---|")
    for k in ff:
        L.append(f"| {k} | {fu[k]} | {ff[k]} |")
    L.append(f"\nThe gate cut trade count from {m_ung.n_trades} to {m_full.n_trades} "
             f"(~{gate_pass:.0f}% of ticks pass the calm filter).\n")
    L.append("\n## Headline (gated, net of real ~62c spread)\n")
    L.append("| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |")
    L.append("|---|---|---|---|")
    for k in ff:
        L.append(f"| {k} | {ff[k]} | {fo[k]} | {fw[k]} |")
    L.append("\n## Walk-forward folds\n")
    L.append("| fold | train net$/trade | train n | picked params | test n | test net$/trade | test PF | test Sharpe |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in folds:
        L.append(f"| {r['fold']} | {r['train_net']:.2f} | {r['train_n']} | {r['params']} | "
                 f"{r['test_n']} | {r['test_net']:.2f} | {r['test_pf']:.2f} | {r['test_sharpe']:.3f} |")
    L.append("\n## Walk-forward correlation (WFC)\n")
    L.append(f"- Params compared (n>= {MIN_TRADES} both halves): **{wfc['n_pts']}**")
    L.append(f"- **WFC(net $/trade) rho = {wfc['rho_net']:.2f}** | WFC(Sharpe) rho = {wfc['rho_sharpe']:.2f}")
    L.append(f"- {_wfc_verdict(wfc['rho_net'])}\n")
    L.append("\n## Cost sensitivity (gated frozen trades)\n")
    L.append("**FULL 91d:**\n")
    L += _sweep_tbl(sf)
    L.append("\n**OOS:**\n")
    L += _sweep_tbl(so)
    L.append(f"\n**Break-even all-in cost:** FULL **{be_full:.1f}c**, OOS **{be_oos:.1f}c**.\n")
    L.append("\n## Honest verdict\n")
    L.append(_verdict(m_full, m_wf, m_ung, wfc, be_full))
    (OUT / "RESULTS_regime_reversion.md").write_text("\n".join(L) + "\n")


def _wfc_verdict(rho: float) -> str:
    if np.isnan(rho):
        return "Too few comparable params for WFC."
    if rho < 0.2:
        return "**rho ~ 0 => OVERFIT / no stable structure** across the parameter surface."
    if rho < 0.5:
        return "Weak positive WFC — fragile structure."
    return "Moderate/strong WFC — parameter surface is stable across halves."


def _verdict(m_full, m_wf, m_ung, wfc, be_full) -> str:
    v = []
    helped = m_full.net_exp_cents > m_ung.net_exp_cents
    v.append(f"- Calm gate {'IMPROVED' if helped else 'did NOT improve'} net expectancy vs "
             f"ungated v0 ({m_ung.net_exp_cents:+.1f}c -> {m_full.net_exp_cents:+.1f}c/trade full).")
    v.append(f"- Still {'PROFITABLE' if m_wf.net_exp_usd_lot>0 else 'a loser'} at real ~62c: "
             f"walk-forward OOS {m_wf.net_exp_cents:+.1f}c/trade ({m_wf.total_net_usd:+.0f}$ over "
             f"{m_wf.n_trades} trades).")
    v.append(f"- Gross edge {m_full.gross_exp_price*100:+.1f}c => break-even ~{be_full:.0f}c. "
             f"{'Above raw/ECN spread.' if be_full>=15 else 'Below raw spread — cheap execution cannot rescue it.'}")
    v.append(f"- WFC(net) rho={wfc['rho_net']:.2f}: "
             f"{'some stable structure.' if wfc['rho_net']>=0.2 else 'noise, nothing stable to tune.'}")
    return "\n".join(v)


if __name__ == "__main__":
    main()
