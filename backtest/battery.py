"""XAUUSD scalping strategy BATTERY on Dukascopy 91d (real ~62c spread + 3c/side).

Each strategy module exposes:
  NAME: str
  build_all(td) -> (combos: list[dict], built: list[(long, short, atr, ExitCfg)])
where each combo dict has a 'label' plus its param fields, and built[i] holds the
FULL-LENGTH entry masks / per-tick ATR / exit config for that combo.

The harness runs, per strategy: 70/30 IS-grid trials -> WFC -> rolling walk-forward
(OOS-only) -> cost sweep -> writes RESULTS_<name>.md immediately. Then a combined
RESULTS_battery.md scoreboard ranked by WF-OOS net expectancy and WFC rho, with a
multiple-testing (deflated-Sharpe) view over ALL trials across ALL strategies.

Honesty notes baked into the report: ONE regime (a trending bull quarter) => any
winner is a HYPOTHESIS, not proof; net-of-62c results are expected to be negative,
so we surface GROSS edge + break-even cost to see what's worth chasing at raw cost.
"""
from __future__ import annotations

import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

from data_loader import load_ticks, time_split, CONTRACT_OZ, TickData
from engine import build_static, Static, Trade
from engine_generic import run_generic
from metrics import compute, Metrics

import strat_orb, strat_squeeze, strat_donchian, strat_pullback, strat_impulse, strat_roundnum

DATA = Path(__file__).resolve().parent.parent / "data" / "dukascopy" / "XAUUSD_ticks.parquet"
OUT = Path(__file__).resolve().parent
MIN_TRADES = 20
N_BLOCKS = 9
TRAIN_BLOCKS = 2
COST_LEVELS = [60.0, 40.0, 30.0, 20.0, 15.0, 10.0]

STRATEGIES = [strat_orb, strat_squeeze, strat_donchian, strat_pullback,
              strat_impulse, strat_roundnum]


def _span(td: TickData, lo: int, hi: int) -> float:
    return (td.time_ms[hi - 1] - td.time_ms[lo]) / 1000.0


def _wfc(rows: list[dict]) -> dict:
    m = [r for r in rows if r["is_n"] >= MIN_TRADES and r["oos_n"] >= MIN_TRADES]
    out = {"n_pts": len(m)}
    if len(m) >= 3:
        a = np.array([r["is_net_usd"] for r in m])
        b = np.array([r["oos_net_usd"] for r in m])
        sa = np.array([r["is_sharpe"] for r in m])
        sb = np.array([r["oos_sharpe"] for r in m])
        out["rho_net"] = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else float("nan")
        out["rho_sharpe"] = float(np.corrcoef(sa, sb)[0, 1]) if sa.std() > 0 and sb.std() > 0 else float("nan")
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


def evaluate(mod, td: TickData, st: Static) -> dict:
    t0 = time.time()
    combos, built = mod.build_all(td)
    n = len(td)
    is_idx, oos_idx = time_split(td, 0.70)
    is_lo, is_hi = 0, int(is_idx[-1]) + 1
    oos_lo, oos_hi = int(oos_idx[0]), n
    is_span, oos_span = _span(td, is_lo, is_hi), _span(td, oos_lo, oos_hi)

    rows = []
    for c, (lm, sm, atr, cfg) in zip(combos, built):
        m_is = compute(run_generic(st, lm, sm, atr, cfg, is_lo, is_hi), is_span)
        m_oos = compute(run_generic(st, lm, sm, atr, cfg, oos_lo, oos_hi), oos_span)
        rows.append({"strategy": mod.NAME, **c,
                     "is_n": m_is.n_trades, "is_net_usd": m_is.net_exp_usd_lot,
                     "is_gross_c": m_is.gross_exp_price * 100, "is_pf": m_is.profit_factor,
                     "is_sharpe": m_is.sharpe_per_trade,
                     "oos_n": m_oos.n_trades, "oos_net_usd": m_oos.net_exp_usd_lot,
                     "oos_pf": m_oos.profit_factor, "oos_sharpe": m_oos.sharpe_per_trade})
    wfc = _wfc(rows)

    elig = [r for r in rows if r["is_n"] >= MIN_TRADES] or rows
    best_row = sorted(elig, key=lambda r: r["is_net_usd"], reverse=True)[0]
    fi = next(i for i, c in enumerate(combos) if c["label"] == best_row["label"])
    lm, sm, atr, cfg = built[fi]
    m_full = compute(run_generic(st, lm, sm, atr, cfg, 0, n), _span(td, 0, n))
    m_oos_f = compute(run_generic(st, lm, sm, atr, cfg, oos_lo, oos_hi), oos_span)

    # rolling walk-forward
    bounds = np.linspace(0, n, N_BLOCKS + 1, dtype=np.int64)
    wf_trades: list[Trade] = []
    wf_span = 0.0
    folds = []
    for i in range(TRAIN_BLOCKS, N_BLOCKS):
        tr_lo, tr_hi = int(bounds[i - TRAIN_BLOCKS]), int(bounds[i])
        te_lo, te_hi = int(bounds[i]), int(bounds[i + 1])
        bi, bnet, bn = None, -1e18, 0
        for k, (lm2, sm2, atr2, cfg2) in enumerate(built):
            m = compute(run_generic(st, lm2, sm2, atr2, cfg2, tr_lo, tr_hi), _span(td, tr_lo, tr_hi))
            if m.n_trades >= MIN_TRADES and m.net_exp_usd_lot > bnet:
                bi, bnet, bn = k, m.net_exp_usd_lot, m.n_trades
        if bi is None:
            continue
        lm2, sm2, atr2, cfg2 = built[bi]
        te = run_generic(st, lm2, sm2, atr2, cfg2, te_lo, te_hi)
        m_te = compute(te, _span(td, te_lo, te_hi))
        wf_trades.extend(te)
        wf_span += _span(td, te_lo, te_hi)
        folds.append({"fold": i - TRAIN_BLOCKS + 1, "train_net": bnet, "train_n": bn,
                      "params": combos[bi]["label"], "test_n": m_te.n_trades,
                      "test_net": m_te.net_exp_usd_lot, "test_pf": m_te.profit_factor})
    m_wf = compute(wf_trades, wf_span)

    gfull = np.array([t.gross_price for t in run_generic(st, lm, sm, atr, cfg, 0, n)])
    goos = np.array([t.gross_price for t in run_generic(st, lm, sm, atr, cfg, oos_lo, oos_hi)])
    be_full = float(gfull.mean() * 100) if len(gfull) else 0.0
    be_oos = float(goos.mean() * 100) if len(goos) else 0.0

    _write_strategy(mod.NAME, best_row["label"], m_full, m_oos_f, m_wf, folds, wfc,
                    _sweep(gfull), _sweep(goos), be_full, be_oos, len(combos), time.time() - t0)

    return {"name": mod.NAME, "rows": rows, "wfc": wfc, "frozen": best_row["label"],
            "m_full": m_full, "m_oos": m_oos_f, "m_wf": m_wf,
            "be_full": be_full, "be_oos": be_oos, "n_combos": len(combos)}


def _mrow(m: Metrics) -> dict:
    return {"n": m.n_trades, "net$/trade": f"{m.net_exp_usd_lot:+.2f}",
            "gross c/trade": f"{m.gross_exp_price*100:+.2f}", "win%": f"{m.win_rate*100:.1f}",
            "avg win $": f"{m.avg_win_usd:.0f}", "avg loss $": f"{m.avg_loss_usd:.0f}",
            "PF": f"{m.profit_factor:.2f}", "Sharpe/trade": f"{m.sharpe_per_trade:.3f}",
            "maxDD $": f"{m.max_drawdown_usd:.0f}", "total net $": f"{m.total_net_usd:.0f}",
            "tgt/stop/trail/hold%": f"{m.pct_target*100:.0f}/{m.pct_stop*100:.0f}/"
                                    f"{(1-m.pct_target-m.pct_stop-m.pct_maxhold)*100:.0f}/{m.pct_maxhold*100:.0f}"}


def _sweep_tbl(rows) -> list[str]:
    out = ["| all-in cost (c) | net c/trade | win % | PF | total net $ |", "|---|---|---|---|---|"]
    for r in rows:
        out.append(f"| {r['cost']:.0f} | {r['net']:+.2f} | {r['win']*100:.1f} | {r['pf']:.2f} | {r['total']:+.0f} |")
    return out


def _write_strategy(name, frozen, m_full, m_oos, m_wf, folds, wfc, sf, so,
                    be_full, be_oos, n_combos, runtime) -> None:
    ff, fo, fw = _mrow(m_full), _mrow(m_oos), _mrow(m_wf)
    L = [f"# XAUUSD {name} — 91-day Walk-Forward\n",
         "Real ~62c per-tick Dukascopy spread + 3c/side slippage; fills on real ask/bid. "
         "Gross = mid-to-mid (zero cost). ONE regime (trending bull quarter) => any positive "
         "result is a hypothesis, not proof.\n",
         f"- Frozen params (best IS 70/30): **{frozen}**. Trials: {n_combos}. Runtime {runtime:.0f}s.\n",
         "\n## Headline (net of real ~62c spread)\n",
         "| Metric | FULL 91d | OOS (last 30%) | ROLLING WALK-FWD (OOS-only) |", "|---|---|---|---|"]
    for k in ff:
        L.append(f"| {k} | {ff[k]} | {fo[k]} | {fw[k]} |")
    L.append("\n## Walk-forward folds\n")
    L.append("| fold | train net$/trade | train n | picked | test n | test net$/trade | test PF |")
    L.append("|---|---|---|---|---|---|---|")
    for r in folds:
        L.append(f"| {r['fold']} | {r['train_net']:.2f} | {r['train_n']} | {r['params']} | "
                 f"{r['test_n']} | {r['test_net']:.2f} | {r['test_pf']:.2f} |")
    L.append(f"\n## WFC\n- params compared: {wfc['n_pts']}; **WFC(net) rho = {wfc['rho_net']:.2f}**, "
             f"WFC(Sharpe) rho = {wfc['rho_sharpe']:.2f}")
    L.append("\n## Cost sensitivity (frozen trades)\n**FULL 91d:**\n")
    L += _sweep_tbl(sf)
    L.append("\n**OOS:**\n")
    L += _sweep_tbl(so)
    L.append(f"\n**Break-even all-in cost:** FULL **{be_full:.1f}c**, OOS **{be_oos:.1f}c**.\n")
    (OUT / f"RESULTS_{name}.md").write_text("\n".join(L) + "\n")


def _norm_sf(t: float) -> float:  # two-sided p from t (normal approx)
    return 2.0 * (1.0 - 0.5 * (1.0 + math.erf(abs(t) / math.sqrt(2.0))))


def main() -> None:
    t0 = time.time()
    print("loading data ...")
    td = load_ticks(DATA)
    st = build_static(td)
    print(f"  {len(td):,} ticks, spread {np.median(td.spread)*100:.0f}c")

    summaries = []
    all_rows = []
    for mod in STRATEGIES:
        print(f"\n=== {mod.NAME} ===")
        s = evaluate(mod, td, st)
        summaries.append(s)
        all_rows.extend(s["rows"])
        print(f"  frozen={s['frozen']}  WF-OOS net$/trade={s['m_wf'].net_exp_usd_lot:.2f} "
              f"gross_c(full)={s['m_full'].gross_exp_price*100:.1f} WFC={s['wfc']['rho_net']:.2f} "
              f"BE_full={s['be_full']:.0f}c -> RESULTS_{mod.NAME}.md")

    pd.DataFrame(all_rows).to_csv(OUT / "trials_battery.csv", index=False)
    N = len(all_rows)

    # deflated view: Bonferroni over all trials, judged on WF-OOS per-trade sharpe.
    ranked = sorted(summaries, key=lambda s: s["m_wf"].net_exp_usd_lot, reverse=True)
    _write_battery(ranked, N, td, time.time() - t0)
    print(f"\nBATTERY done {time.time()-t0:.0f}s, {N} total trials -> RESULTS_battery.md")


def _write_battery(ranked, N, td, runtime) -> None:
    L = ["# XAUUSD Scalping Strategy BATTERY — combined scoreboard\n",
         f"6 momentum/volatility strategies on 23.9M Dukascopy ticks / 91 days, real ~62c "
         f"spread + 3c/side slippage, identical harness (IS 70/30 grid -> rolling walk-forward "
         f"-> WFC). **{N} total trials logged** across all strategies (`trials_battery.csv`).\n",
         "\n## HONEST CAVEATS\n",
         "- **One regime only.** This is a single trending bull quarter (gold $3941->4892). A "
         "strategy that shines here is a HYPOTHESIS; it must be re-validated across calm/ranging "
         "and bear regimes before it is believed.\n"
         "- **Multiple testing.** Testing 6 strategies x many params on one quarter WILL throw up "
         "false winners. With N total trials, the naive single-test Sharpe bar is far too low; the "
         "ranking below is by WALK-FORWARD OOS (not IS) and WFC (edge stability), and a deflated "
         "(Bonferroni) view is applied to the best.\n"
         "- **62c cost is punishing.** Net-of-cost results are expected to be negative for all. We "
         "therefore surface GROSS edge + break-even cost to reveal which strategies carry real "
         "signal worth pursuing on a raw/ECN account (~10-20c), separate from which are noise.\n",
         "\n## Scoreboard (ranked by WALK-FORWARD OOS net $/trade)\n",
         "| # | strategy | trials | gross c/trade (full) | WF-OOS net c/trade | WF-OOS n | "
         "break-even c (full/OOS) | WFC rho | verdict |",
         "|---|---|---|---|---|---|---|---|---|"]
    for i, s in enumerate(ranked, 1):
        mf, mw = s["m_full"], s["m_wf"]
        rho = s["wfc"]["rho_net"]
        verdict = _one_verdict(mf, mw, s["be_full"], rho)
        L.append(f"| {i} | {s['name']} | {s['n_combos']} | {mf.gross_exp_price*100:+.1f} | "
                 f"{mw.net_exp_cents:+.1f} | {mw.n_trades} | {s['be_full']:.0f}/{s['be_oos']:.0f} | "
                 f"{rho:+.2f} | {verdict} |")

    # deflated Sharpe on the best WF-OOS strategy
    best = ranked[0]
    mw = best["m_wf"]
    t = mw.sharpe_per_trade * math.sqrt(mw.n_trades) if mw.n_trades > 1 else 0.0
    p_single = _norm_sf(t)
    p_bonf = min(1.0, p_single * N)
    L.append("\n## Deflated-Sharpe (multiple-testing) view\n")
    L.append(f"- Best WF-OOS strategy: **{best['name']}**, WF-OOS per-trade Sharpe "
             f"{mw.sharpe_per_trade:+.3f} over {mw.n_trades} trades (t={t:+.2f}).")
    L.append(f"- Single-test p ~ {p_single:.3f}; **Bonferroni-adjusted over N={N} trials: "
             f"p ~ {p_bonf:.3f}**.")
    L.append(f"- {'No strategy clears the multiple-testing bar with a POSITIVE net edge — nothing to promote.' if mw.net_exp_usd_lot <= 0 or p_bonf > 0.05 else 'Survives deflation — candidate for multi-regime validation.'}\n")

    # gross-edge shortlist
    by_gross = sorted(ranked, key=lambda s: s["m_full"].gross_exp_price, reverse=True)
    L.append("\n## Gross-edge shortlist (what to validate at raw/ECN cost)\n")
    for s in by_gross:
        mf = s["m_full"]
        tag = ("WORTH CHASING (gross edge + break-even above raw spread)" if s["be_full"] >= 20 and s["wfc"]["rho_net"] >= 0.2
               else "gross edge but UNSTABLE (WFC~0) — needs more data" if s["be_full"] >= 20
               else "NOISE / no gross edge")
        L.append(f"- **{s['name']}**: gross {mf.gross_exp_price*100:+.1f}c/trade, break-even "
                 f"{s['be_full']:.0f}c, WFC {s['wfc']['rho_net']:+.2f} -> {tag}")
    L.append(f"\n_Runtime {runtime:.0f}s._\n")
    (OUT / "RESULTS_battery.md").write_text("\n".join(L) + "\n")


def _one_verdict(mf, mw, be, rho) -> str:
    if mw.net_exp_usd_lot > 0:
        return "net-POSITIVE OOS at 62c (rare — audit)"
    if be >= 20 and rho >= 0.2:
        return "real gross edge, stable — validate at raw cost"
    if be >= 20:
        return "gross edge but unstable (WFC~0)"
    return "noise / no gross edge"


if __name__ == "__main__":
    main()
