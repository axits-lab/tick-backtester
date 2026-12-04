"""Impulse continuation (battery #5).

After a strong impulse bar (|return| > imp_k * ATR), enter the FOLLOWING bar in the
impulse direction (shallow-pullback continuation), riding an ATR trailing stop.
"""
from __future__ import annotations

import numpy as np

from data_loader import TickData
from engine_generic import ExitCfg
from stratutil import bar_ctx

NAME = "impulse_cont"
GRID_BAR = [1, 5]
GRID_IMP = [1.5, 2.5]
GRID_TRAIL = [2.0, 3.0]
ATR_N = 14
STOP_ATR = 2.5
SLIP = 0.03


def build_all(td: TickData):
    combos, built = [], []
    for bar in GRID_BAR:
        ctx = bar_ctx(td, f"{bar}min", atr_n=ATR_N)
        b = ctx.bars
        ret = (b["close"] - b["open"])
        atr = np.abs(ret).ewm(alpha=1.0 / ATR_N, adjust=False).mean()  # bar-body ATR proxy
        r = ret.to_numpy()
        a = atr.shift(1).to_numpy()                                    # prior-bar scale
        for imp in GRID_IMP:
            up_imp = (r > imp * a)
            dn_imp = (r < -imp * a)
            # signal fires on the bar AFTER the impulse (continuation entry)
            long_bar = np.zeros(len(r), dtype=bool)
            short_bar = np.zeros(len(r), dtype=bool)
            long_bar[1:] = np.nan_to_num(up_imp[:-1]).astype(bool)
            short_bar[1:] = np.nan_to_num(dn_imp[:-1]).astype(bool)
            lm = ctx.mask(long_bar)
            sm = ctx.mask(short_bar)
            for trail in GRID_TRAIL:
                combos.append({"label": f"bar{bar}_imp{imp}_trail{trail}",
                               "bar": bar, "imp": imp, "trail": trail})
                built.append((lm, sm, ctx.atr_ticks,
                              ExitCfg(stop_atr=STOP_ATR, trail_atr=trail,
                                      exit_opposite=False, max_hold_min=180, slippage=SLIP)))
    return combos, built
