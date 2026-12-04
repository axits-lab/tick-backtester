"""Candidate-driven engine for the momentum/breakout strategy.

Differs from the reversion engine only in exit logic: winners RUN on a trailing
ATR stop (ratcheted from the best price since entry); losers are cut by the same
stop; an opposite breakout or the max-hold cap also closes. Fills stay on real
per-tick ask/bid + slippage via cost_model.
"""
from __future__ import annotations

import numpy as np

import cost_model as cm
from engine import Static, Trade
from strategy_momentum import MomFeatures, MomParams


def run_momentum(st: Static, mf: MomFeatures, p: MomParams, lo: int, hi: int) -> list[Trade]:
    long_b = mf.long_break & mf.warm
    short_b = mf.short_break & mf.warm
    cand = np.where(long_b | short_b)[0]
    cand = cand[(cand >= lo) & (cand < hi)]
    lb = long_b
    atr = mf.atr

    bid, ask, mid, time_ms, seg = st.bid, st.ask, st.mid, st.time_ms, st.seg
    slip = p.slippage
    max_hold_ms = p.max_hold_min * 60_000
    k = p.trail_k
    trades: list[Trade] = []
    next_free = lo

    for c in cand:
        ci = int(c)
        if ci < next_free:
            continue
        side = 1 if lb[ci] else -1
        entry_mid = mid[ci]
        a = float(atr[ci])
        if not np.isfinite(a) or a <= 0:
            continue
        entry_fill = (ask[ci] + slip) if side > 0 else (bid[ci] - slip)
        entry_seg = seg[ci]
        entry_t = time_ms[ci]
        extreme = entry_mid            # best price seen since entry (favourable side)
        reason = "eod"
        exit_i = hi - 1
        j = ci + 1
        while j < hi:
            if seg[j] != entry_seg:
                exit_i, reason = j - 1, "eod"
                break
            if time_ms[j] - entry_t >= max_hold_ms:
                exit_i, reason = j, "maxhold"
                break
            m = mid[j]
            if side > 0:
                if m > extreme:
                    extreme = m
                if short_b[j]:                       # opposite signal
                    exit_i, reason = j, "flip"; break
                if bid[j] <= extreme - k * a:         # trailing stop
                    exit_i, reason = j, "trail"; break
            else:
                if m < extreme:
                    extreme = m
                if long_b[j]:
                    exit_i, reason = j, "flip"; break
                if ask[j] >= extreme + k * a:
                    exit_i, reason = j, "trail"; break
            j += 1

        exit_fill = (bid[exit_i] - slip) if side > 0 else (ask[exit_i] + slip)
        trades.append(Trade(
            side=side, entry_i=ci, exit_i=exit_i,
            entry_fill=entry_fill, exit_fill=exit_fill,
            entry_mid=entry_mid, exit_mid=mid[exit_i],
            pnl_price=cm.trade_pnl_price(side, entry_fill, exit_fill),
            gross_price=cm.gross_pnl_price(side, entry_mid, mid[exit_i]),
            hold_secs=(time_ms[exit_i] - entry_t) / 1000.0,
            reason=reason,
        ))
        next_free = exit_i + 1

    return trades
