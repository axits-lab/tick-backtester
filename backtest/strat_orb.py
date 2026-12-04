"""Opening-Range Breakout (battery #1).

Break of the first `range_min` minutes' range at the London (07:00 UTC) and NY
(13:00 UTC) opens; entries allowed for the rest of the session window. Bracket exit:
ATR hard stop + R-multiple ATR target.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from data_loader import TickData
from engine_generic import ExitCfg
from stratutil import bar_ctx

NAME = "opening_range"
GRID_RANGE = [15, 30]
GRID_STOP = [1.0, 1.5]
GRID_TARGET = [2.0, 4.0]
SESS_LEN_MIN = 240
OPENS_SEC = [7 * 3600, 13 * 3600]     # London 07:00, NY 13:00 UTC
SLIP = 0.03


def build_all(td: TickData):
    ctx = bar_ctx(td, "1min")
    b = ctx.bars
    idx = b.index
    sod = (idx.hour * 3600 + idx.minute * 60 + idx.second).to_numpy()
    date = idx.normalize()
    high, low, close = b["high"], b["low"], b["close"]
    c = close.to_numpy()
    cprev = close.shift(1).to_numpy()

    combos, built = [], []
    for rng in GRID_RANGE:
        rsec = rng * 60
        long_bar = np.zeros(len(c), dtype=bool)
        short_bar = np.zeros(len(c), dtype=bool)
        for op in OPENS_SEC:
            in_or = (sod >= op) & (sod < op + rsec)
            in_sess = (sod >= op + rsec) & (sod < op + SESS_LEN_MIN * 60)
            hh = high.where(in_or).groupby(date).transform("max").to_numpy()
            ll = low.where(in_or).groupby(date).transform("min").to_numpy()
            long_bar |= in_sess & (c > hh) & (cprev <= hh) & ~np.isnan(hh)
            short_bar |= in_sess & (c < ll) & (cprev >= ll) & ~np.isnan(ll)
        lm = ctx.mask(long_bar)
        sm = ctx.mask(short_bar)
        for stop in GRID_STOP:
            for tgt in GRID_TARGET:
                combos.append({"label": f"or{rng}_stop{stop}_tgt{tgt}",
                               "range_min": rng, "stop": stop, "target": tgt})
                built.append((lm, sm, ctx.atr_ticks,
                              ExitCfg(stop_atr=stop, target_atr=tgt, trail_atr=None,
                                      exit_opposite=False, max_hold_min=SESS_LEN_MIN, slippage=SLIP)))
    return combos, built
