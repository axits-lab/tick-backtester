"""Shared per-strategy helpers: bar context + bar-bool -> tick-edge masking."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import bcast
from data_loader import TickData


@dataclass
class BarCtx:
    bars: pd.DataFrame
    pos: np.ndarray
    valid: np.ndarray
    atr_ticks: np.ndarray
    edge: np.ndarray
    not_segfirst: np.ndarray

    def mask(self, bar_bool: np.ndarray) -> np.ndarray:
        """Per-tick entry mask: fires once on the first tick after each qualifying
        completed bar (excludes segment-boundary ticks)."""
        t = bcast.to_ticks(bar_bool.astype(np.float64), self.pos, self.valid, 0.0) > 0.5
        return t & self.edge & self.not_segfirst


def bar_ctx(td: TickData, rule: str, atr_n: int = 14) -> BarCtx:
    bars = bcast.bar_ohlc(td, rule)
    pos, valid = bcast.bar_pos(td, bars.index, rule)
    atr = bcast.atr_bars(bars, atr_n)
    atr_ticks = bcast.to_ticks(atr.to_numpy(), pos, valid)
    edge = bcast.new_bar_edge(pos, valid)
    not_segfirst = ~bcast.seg_first_tick(td)
    return BarCtx(bars, pos, valid, atr_ticks, edge, not_segfirst)
