"""Momentum / breakout strategy -- the OPPOSITE of v0 (trade WITH the move).

Thesis: the high-vol trending regime that destroyed exhaustion-reversion should
favour a trend-follower. Donchian-channel breakout on resampled bars: enter long
on a break above the prior N-bar high, short below the prior N-bar low. Winners
run on a trailing ATR stop / opposite break; losers are cut by the same stop.

Features + entry masks are broadcast to ticks using ONLY completed bars (no look-
ahead). Fills stay on the real per-tick ask/bid via the shared engine.

Free params (<=5):
  1. bar_min   -- resample bar size (minutes)
  2. donch_n   -- Donchian lookback (bars)
  3. trail_k   -- trailing-stop distance = trail_k * ATR
  4. atr_n     -- ATR lookback (bars)   [kept modest; economically standard]
  5. max_hold_min -- max hold (minutes) safety cap
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from data_loader import TickData


@dataclass(frozen=True)
class MomParams:
    bar_min: int
    donch_n: int
    trail_k: float
    atr_n: int = 14
    max_hold_min: int = 120
    slippage: float = 0.03

    def label(self) -> str:
        return f"bar{self.bar_min}_don{self.donch_n}_trail{self.trail_k}_atr{self.atr_n}"


@dataclass
class MomFeatures:
    long_break: np.ndarray    # bool per tick: breakout above prior N-bar high
    short_break: np.ndarray   # bool per tick: breakdown below prior N-bar low
    atr: np.ndarray           # ATR (price) from last completed bar
    warm: np.ndarray          # enough bar history + in-segment


def build_momentum_features(td: TickData, p: MomParams) -> MomFeatures:
    df = td.df
    rule = f"{p.bar_min}min"
    bars = df["mid"].resample(rule).ohlc().dropna()
    high, low, close = bars["high"], bars["low"], bars["close"]

    # Prior N-bar Donchian channel (shifted so it excludes the forming bar).
    upper = high.rolling(p.donch_n).max().shift(1)
    lower = low.rolling(p.donch_n).min().shift(1)

    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1.0 / p.atr_n, adjust=False).mean()

    # A bar's close confirms the break; the signal is actionable only AFTER the
    # bar closes -> stamp at bar-close time, map to ticks via searchsorted.
    long_bar = (close > upper).to_numpy()
    short_bar = (close < lower).to_numpy()
    warm_bar = (~np.isnan(upper.to_numpy())) & (~np.isnan(atr.to_numpy()))
    long_bar = np.where(np.isnan(upper.to_numpy()), False, long_bar)
    short_bar = np.where(np.isnan(lower.to_numpy()), False, short_bar)

    bar_close_ns = (bars.index + pd.Timedelta(rule)).as_unit("ns").astype("int64").to_numpy()
    tick_ns = df.index.as_unit("ns").astype("int64").to_numpy()
    pos = np.searchsorted(bar_close_ns, tick_ns, side="right") - 1
    valid = pos >= 0

    n = len(df)
    long_break = np.zeros(n, dtype=bool)
    short_break = np.zeros(n, dtype=bool)
    atr_arr = np.full(n, np.nan)
    warm = np.zeros(n, dtype=bool)
    long_break[valid] = long_bar[pos[valid]]
    short_break[valid] = short_bar[pos[valid]]
    atr_arr[valid] = atr.to_numpy()[pos[valid]]
    warm[valid] = warm_bar[pos[valid]]

    # only the FIRST tick after a fresh bar-close should fire (edge, not level),
    # else every tick in the breakout bar re-enters. Keep signal on bar-change.
    new_bar = np.zeros(n, dtype=bool)
    new_bar[valid] = np.concatenate(([True], np.diff(pos[valid]) > 0))
    long_break &= new_bar
    short_break &= new_bar

    # segment guard: no signal on the first tick of a new market segment
    seg = td.segment
    seg_change = np.empty(n, dtype=bool)
    seg_change[0] = True
    seg_change[1:] = seg[1:] != seg[:-1]
    warm &= ~seg_change
    return MomFeatures(long_break=long_break, short_break=short_break,
                       atr=atr_arr, warm=warm)
