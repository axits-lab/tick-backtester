"""Generic candidate-driven engine with a configurable bracket/trailing exit.

Covers every battery strategy's exit style via one loop:
- hard ATR stop (required),
- optional fixed R-multiple ATR target,
- optional trailing ATR stop (ratcheted from best price since entry),
- optional opposite-signal exit,
- max-hold cap.

Fills stay on real per-tick ask/bid + slippage. Entry on the signal tick's quote.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import cost_model as cm
from engine import Static, Trade


@dataclass(frozen=True)
class ExitCfg:
    stop_atr: float
    target_atr: float | None = None
    trail_atr: float | None = None
    exit_opposite: bool = False
    max_hold_min: int = 240
    slippage: float = 0.03


def run_generic(st: Static, long_mask: np.ndarray, short_mask: np.ndarray,
                atr: np.ndarray, cfg: ExitCfg, lo: int, hi: int) -> list[Trade]:
    cand = np.where(long_mask | short_mask)[0]
    cand = cand[(cand >= lo) & (cand < hi)]
    lm = long_mask
    sm = short_mask

    bid, ask, mid, time_ms, seg = st.bid, st.ask, st.mid, st.time_ms, st.seg
    slip = cfg.slippage
    max_hold_ms = cfg.max_hold_min * 60_000
    ks = cfg.stop_atr
    kt = cfg.target_atr
    ktr = cfg.trail_atr
    use_opp = cfg.exit_opposite
    trades: list[Trade] = []
    next_free = lo

    for c in cand:
        ci = int(c)
        if ci < next_free:
            continue
        side = 1 if lm[ci] else -1
        a = float(atr[ci])
        if not np.isfinite(a) or a <= 0:
            continue
        entry_mid = mid[ci]
        entry_fill = (ask[ci] + slip) if side > 0 else (bid[ci] - slip)
        if side > 0:
            stop_px = entry_mid - ks * a
            tgt_px = entry_mid + kt * a if kt is not None else None
        else:
            stop_px = entry_mid + ks * a
            tgt_px = entry_mid - kt * a if kt is not None else None

        entry_seg = seg[ci]
        entry_t = time_ms[ci]
        extreme = entry_mid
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
            if side > 0:
                if use_opp and sm[j]:
                    exit_i, reason = j, "flip"; break
                m = mid[j]
                if m > extreme:
                    extreme = m
                b = bid[j]
                if b <= stop_px:
                    exit_i, reason = j, "stop"; break
                if ktr is not None and b <= extreme - ktr * a:
                    exit_i, reason = j, "trail"; break
                if tgt_px is not None and b >= tgt_px:
                    exit_i, reason = j, "target"; break
            else:
                if use_opp and lm[j]:
                    exit_i, reason = j, "flip"; break
                m = mid[j]
                if m < extreme:
                    extreme = m
                ak = ask[j]
                if ak >= stop_px:
                    exit_i, reason = j, "stop"; break
                if ktr is not None and ak >= extreme + ktr * a:
                    exit_i, reason = j, "trail"; break
                if tgt_px is not None and ak <= tgt_px:
                    exit_i, reason = j, "target"; break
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
