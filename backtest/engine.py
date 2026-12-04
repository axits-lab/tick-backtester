"""Event-driven single-position backtest engine (candidate-driven).

Realism rules (method-armor):
- Next-tick entry: a signal on tick i opens at tick i's real quote; the signal used
  only features<=i. Exits fill on the real bid/ask at the exit tick + slippage.
- One position at a time. Target = anchor A captured at entry; stop = atr_k*ATR
  beyond the entry extreme; else max-hold.

Performance: the static price/time/segment arrays are converted to Python lists
ONCE (build_static) and reused across every param combo. Each run only iterates
over CANDIDATE entry ticks (np.where on the signal), then scans forward over the
short holding window -- so cost scales with trade count, not the 24M tick stream.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import cost_model as cm
from features import Features
from strategy import Params, entry_signals


@dataclass
class Trade:
    side: int
    entry_i: int
    exit_i: int
    entry_fill: float
    exit_fill: float
    entry_mid: float
    exit_mid: float
    pnl_price: float
    gross_price: float
    hold_secs: float
    reason: str


@dataclass
class Static:
    bid: list[float]
    ask: list[float]
    mid: list[float]
    time_ms: list[int]
    seg: list[int]
    n: int


def build_static(td) -> Static:
    return Static(bid=td.bid.tolist(), ask=td.ask.tolist(), mid=td.mid.tolist(),
                  time_ms=td.time_ms.tolist(), seg=td.segment.tolist(), n=len(td))


def run(st: Static, f: Features, p: Params, lo: int, hi: int) -> list[Trade]:
    long_sig, short_sig = entry_signals(f, p)
    return run_with_signals(st, long_sig, short_sig, f.anchor, f.atr, p, lo, hi)


def run_with_signals(st: Static, long_sig: np.ndarray, short_sig: np.ndarray,
                     anchor: np.ndarray, atr: np.ndarray, p: Params,
                     lo: int, hi: int) -> list[Trade]:
    """Reversion-style engine with externally supplied entry masks (e.g. after a
    regime gate). Same fills/exits as `run`."""
    cand = np.where(long_sig | short_sig)[0]
    cand = cand[(cand >= lo) & (cand < hi)]
    lsig = long_sig

    bid, ask, mid, time_ms, seg = st.bid, st.ask, st.mid, st.time_ms, st.seg
    slip = p.slippage
    max_hold_ms = p.max_hold_secs * 1000
    k = p.atr_k
    trades: list[Trade] = []
    next_free = lo

    for c in cand:
        ci = int(c)
        if ci < next_free:
            continue
        side = 1 if lsig[ci] else -1
        entry_mid = mid[ci]
        target = float(anchor[ci])
        a = float(atr[ci])
        if side > 0:
            entry_fill = ask[ci] + slip
            stop = entry_mid - k * a
        else:
            entry_fill = bid[ci] - slip
            stop = entry_mid + k * a

        entry_seg = seg[ci]
        entry_t = time_ms[ci]
        reason = "eod"
        exit_i = hi - 1
        j = ci + 1
        while j < hi:
            if seg[j] != entry_seg:
                exit_i = j - 1
                reason = "eod"
                break
            if time_ms[j] - entry_t >= max_hold_ms:
                exit_i, reason = j, "maxhold"
                break
            if side > 0:
                b = bid[j]
                if b >= target:
                    exit_i, reason = j, "target"; break
                if b <= stop:
                    exit_i, reason = j, "stop"; break
            else:
                ak = ask[j]
                if ak <= target:
                    exit_i, reason = j, "target"; break
                if ak >= stop:
                    exit_i, reason = j, "stop"; break
            j += 1

        exit_fill = (bid[exit_i] - slip) if side > 0 else (ask[exit_i] + slip)
        exit_mid = mid[exit_i]
        trades.append(Trade(
            side=side, entry_i=ci, exit_i=exit_i,
            entry_fill=entry_fill, exit_fill=exit_fill,
            entry_mid=entry_mid, exit_mid=exit_mid,
            pnl_price=cm.trade_pnl_price(side, entry_fill, exit_fill),
            gross_price=cm.gross_pnl_price(side, entry_mid, exit_mid),
            hold_secs=(time_ms[exit_i] - entry_t) / 1000.0,
            reason=reason,
        ))
        next_free = exit_i + 1

    return trades


# Back-compat wrapper for run.py / cost_sweep.py (older positional signature).
def run_backtest(f: Features, td_bid, td_ask, td_mid, td_time, td_seg,
                 lo: int, hi: int, p: Params) -> list[Trade]:
    st = Static(bid=td_bid.tolist(), ask=td_ask.tolist(), mid=td_mid.tolist(),
                time_ms=td_time.tolist(), seg=td_seg.tolist(), n=len(td_bid))
    return run(st, f, p, lo, hi)
