"""Volatility-squeeze breakout (battery #2).

Low-vol contraction (Bollinger bandwidth in a low trailing percentile) primes the
setup; enter on the expansion break of the prior BB_N-bar channel. ATR trailing exit.
"""
from __future__ import annotations

import numpy as np

from data_loader import TickData
from engine_generic import ExitCfg
from stratutil import bar_ctx

NAME = "vol_squeeze"
GRID_BAR = [5, 15]
GRID_SQPCT = [30.0, 50.0]
GRID_TRAIL = [2.5, 3.5]
BB_N = 20
REF = 300               # trailing bars for the bandwidth percentile
STOP_ATR = 3.0
SLIP = 0.03


def build_all(td: TickData):
    combos, built = [], []
    for bar in GRID_BAR:
        ctx = bar_ctx(td, f"{bar}min")
        b = ctx.bars
        close, high, low = b["close"], b["high"], b["low"]
        ma = close.rolling(BB_N).mean()
        sd = close.rolling(BB_N).std()
        bandwidth = (4.0 * sd / ma)               # (upper-lower)/mid proxy
        upper = high.rolling(BB_N).max().shift(1).to_numpy()
        lower = low.rolling(BB_N).min().shift(1).to_numpy()
        c = close.to_numpy()
        for sqpct in GRID_SQPCT:
            thr = bandwidth.rolling(REF, min_periods=REF // 4).quantile(sqpct / 100.0).shift(1)
            squeeze_prev = (bandwidth.shift(1) <= thr).to_numpy()   # calm just before
            long_bar = squeeze_prev & (c > upper) & ~np.isnan(upper)
            short_bar = squeeze_prev & (c < lower) & ~np.isnan(lower)
            lm = ctx.mask(np.nan_to_num(long_bar).astype(bool))
            sm = ctx.mask(np.nan_to_num(short_bar).astype(bool))
            for trail in GRID_TRAIL:
                combos.append({"label": f"bar{bar}_sq{sqpct:.0f}_trail{trail}",
                               "bar": bar, "sqpct": sqpct, "trail": trail})
                built.append((lm, sm, ctx.atr_ticks,
                              ExitCfg(stop_atr=STOP_ATR, trail_atr=trail,
                                      exit_opposite=False, max_hold_min=240, slippage=SLIP)))
    return combos, built
