"""Round-number reaction (battery #6) — BREAK and FADE variants at $X00/$X50.

Levels every $50. BREAK: bar closes through a level in its direction (continuation).
FADE: bar pierces a level intrabar but closes back on the origin side (rejection),
faded back toward the level. Bracket ATR stop + R-multiple target.
"""
from __future__ import annotations

import numpy as np

from data_loader import TickData
from engine_generic import ExitCfg
from stratutil import bar_ctx

NAME = "round_number"
GRID_BAR = [5, 15]
GRID_VARIANT = ["break", "fade"]
GRID_TARGET = [2.0, 4.0]
STEP = 50.0
STOP_ATR = 1.5
SLIP = 0.03


def build_all(td: TickData):
    combos, built = [], []
    for bar in GRID_BAR:
        ctx = bar_ctx(td, f"{bar}min")
        b = ctx.bars
        o, h, l, c = (b["open"].to_numpy(), b["high"].to_numpy(),
                      b["low"].to_numpy(), b["close"].to_numpy())
        cprev = b["close"].shift(1).to_numpy()

        # BREAK: crossed a 50-level from prev close to close.
        brk_up = np.floor(c / STEP) > np.floor(cprev / STEP)
        brk_dn = np.floor(c / STEP) < np.floor(cprev / STEP)

        # FADE: high pierced the next level above but closed back below it (short);
        # low pierced the next level below but closed back above it (long).
        next_up = np.ceil(cprev / STEP) * STEP
        next_dn = np.floor(cprev / STEP) * STEP
        fade_short = (h >= next_up) & (c < next_up) & (o < next_up)
        fade_long = (l <= next_dn) & (c > next_dn) & (o > next_dn)

        for variant in GRID_VARIANT:
            if variant == "break":
                long_bar = np.nan_to_num(brk_up).astype(bool)
                short_bar = np.nan_to_num(brk_dn).astype(bool)
            else:
                long_bar = np.nan_to_num(fade_long).astype(bool)
                short_bar = np.nan_to_num(fade_short).astype(bool)
            lm = ctx.mask(long_bar)
            sm = ctx.mask(short_bar)
            for tgt in GRID_TARGET:
                combos.append({"label": f"bar{bar}_{variant}_tgt{tgt}",
                               "bar": bar, "variant": variant, "target": tgt})
                built.append((lm, sm, ctx.atr_ticks,
                              ExitCfg(stop_atr=STOP_ATR, target_atr=tgt, trail_atr=None,
                                      exit_opposite=False, max_hold_min=180, slippage=SLIP)))
    return combos, built
