"""Bar->tick broadcast helpers (causal: ticks see only COMPLETED bars).

Every strategy resamples mid to bars, computes a per-bar signal, then maps it back
to ticks so a signal is actionable only on the FIRST tick after the bar closes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from data_loader import TickData


def bar_ohlc(td: TickData, rule: str) -> pd.DataFrame:
    return td.df["mid"].resample(rule).ohlc().dropna()


def bar_pos(td: TickData, bar_index: pd.DatetimeIndex, rule: str) -> tuple[np.ndarray, np.ndarray]:
    """For each tick return the index of the last COMPLETED bar (-1 if none)."""
    bar_close_ns = (bar_index + pd.Timedelta(rule)).as_unit("ns").astype("int64").to_numpy()
    tick_ns = td.df.index.as_unit("ns").astype("int64").to_numpy()
    pos = np.searchsorted(bar_close_ns, tick_ns, side="right") - 1
    valid = pos >= 0
    return pos, valid


def to_ticks(values: np.ndarray, pos: np.ndarray, valid: np.ndarray,
             fill: float = np.nan, dtype=np.float64) -> np.ndarray:
    n = len(pos)
    out = np.full(n, fill, dtype=dtype)
    out[valid] = values[pos[valid]]
    return out


def new_bar_edge(pos: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """True on the first tick that sees a newly-completed bar (signal fires once)."""
    n = len(pos)
    edge = np.zeros(n, dtype=bool)
    idx = np.where(valid)[0]
    if len(idx) == 0:
        return edge
    p = pos[idx]
    changed = np.concatenate(([True], p[1:] != p[:-1]))
    edge[idx] = changed
    return edge


def seg_first_tick(td: TickData) -> np.ndarray:
    seg = td.segment
    n = len(seg)
    m = np.zeros(n, dtype=bool)
    m[0] = True
    m[1:] = seg[1:] != seg[:-1]
    return m


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False).mean()


def atr_bars(bars: pd.DataFrame, n: int) -> pd.Series:
    high, low, close = bars["high"], bars["low"], bars["close"]
    pc = close.shift(1)
    tr = pd.concat([high - low, (high - pc).abs(), (low - pc).abs()], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / n, adjust=False).mean()
