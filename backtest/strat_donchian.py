"""Donchian breakout + EMA-slope trend filter + ATR trailing stop (battery #3)."""
from __future__ import annotations

import itertools

import numpy as np

from data_loader import TickData
from engine_generic import ExitCfg
from stratutil import bar_ctx

NAME = "donchian_trend"
GRID_BAR = [5, 15]
GRID_DON = [20, 55]
GRID_TRAIL = [2.5, 3.5]
EMA_SPAN = 50
STOP_ATR = 3.0          # wide hard stop; trailing does the real work
SLIP = 0.03


def build_all(td: TickData):
    combos, built = [], []
    for bar in [5, 15]:
        ctx = bar_ctx(td, f"{bar}min")
        b = ctx.bars
        close, high, low = b["close"], b["high"], b["low"]
        ema = close.ewm(span=EMA_SPAN, adjust=False).mean()
        up_trend = ((ema.diff() > 0) & (close > ema)).to_numpy()
        dn_trend = ((ema.diff() < 0) & (close < ema)).to_numpy()
        for don in GRID_DON:
            upper = high.rolling(don).max().shift(1).to_numpy()
            lower = low.rolling(don).min().shift(1).to_numpy()
            c = close.to_numpy()
            long_bar = (c > upper) & up_trend & ~np.isnan(upper)
            short_bar = (c < lower) & dn_trend & ~np.isnan(lower)
            lm = ctx.mask(np.nan_to_num(long_bar).astype(bool))
            sm = ctx.mask(np.nan_to_num(short_bar).astype(bool))
            for trail in GRID_TRAIL:
                combos.append({"label": f"bar{bar}_don{don}_trail{trail}",
                               "bar": bar, "don": don, "trail": trail})
                built.append((lm, sm, ctx.atr_ticks,
                              ExitCfg(stop_atr=STOP_ATR, trail_atr=trail,
                                      exit_opposite=True, max_hold_min=240, slippage=SLIP)))
    return combos, built
