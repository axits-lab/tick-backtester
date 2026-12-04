"""Trend-pullback continuation (battery #4).

Established trend (fast EMA vs slow EMA); enter WITH the trend when price pulls back
to the fast EMA and reclaims it (dip-and-go). ATR trailing exit.
"""
from __future__ import annotations

import numpy as np

from data_loader import TickData
from engine_generic import ExitCfg
from stratutil import bar_ctx

NAME = "trend_pullback"
GRID_BAR = [5, 15]
GRID_FAST = [20, 34]
GRID_TRAIL = [2.5, 3.5]
EMA_SLOW = 100
STOP_ATR = 2.5
SLIP = 0.03


def build_all(td: TickData):
    combos, built = [], []
    for bar in GRID_BAR:
        ctx = bar_ctx(td, f"{bar}min")
        close = ctx.bars["close"]
        slow = close.ewm(span=EMA_SLOW, adjust=False).mean()
        for fast_span in GRID_FAST:
            fast = close.ewm(span=fast_span, adjust=False).mean()
            c = close.to_numpy()
            f = fast.to_numpy()
            s = slow.to_numpy()
            fprev = fast.shift(1).to_numpy()
            cprev = close.shift(1).to_numpy()
            up = (f > s)
            dn = (f < s)
            # pullback-and-reclaim: prior close at/below fast EMA, now back above (uptrend)
            long_bar = up & (cprev <= fprev) & (c > f)
            short_bar = dn & (cprev >= fprev) & (c < f)
            long_bar = np.nan_to_num(long_bar).astype(bool)
            short_bar = np.nan_to_num(short_bar).astype(bool)
            lm = ctx.mask(long_bar)
            sm = ctx.mask(short_bar)
            for trail in GRID_TRAIL:
                combos.append({"label": f"bar{bar}_fast{fast_span}_trail{trail}",
                               "bar": bar, "fast": fast_span, "trail": trail})
                built.append((lm, sm, ctx.atr_ticks,
                              ExitCfg(stop_atr=STOP_ATR, trail_atr=trail,
                                      exit_opposite=True, max_hold_min=240, slippage=SLIP)))
    return combos, built
