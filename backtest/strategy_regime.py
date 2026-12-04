"""Volatility regime gate for TEST B (regime-gated reversion).

v0 exhaustion-reversion got run over in the high-vol trending quarter. Hypothesis:
reversion only pays in CALM windows. Gate: allow a fade only when the current
(completed) 1-min bar's ATR sits in a LOW trailing percentile of its own recent
distribution -- i.e. volatility is currently below normal.

Causal: the reference quantile is computed over a trailing window and shifted, and
the gate is broadcast to ticks from completed bars only (no look-ahead).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from data_loader import TickData

ATR_N: int = 14
REF_BARS: int = 1440   # ~1 trading day of 1-min bars for the trailing distribution


def low_vol_gate(td: TickData, vol_pct: float) -> np.ndarray:
    """Bool per tick: True when the last completed 1-min ATR is <= its trailing
    `vol_pct` percentile (calm regime)."""
    df = td.df
    bars = df["mid"].resample("1min").ohlc().dropna()
    high, low, close = bars["high"], bars["low"], bars["close"]
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1.0 / ATR_N, adjust=False).mean()

    q = atr.rolling(REF_BARS, min_periods=REF_BARS // 4).quantile(vol_pct / 100.0).shift(1)
    gate_bar = (atr <= q).to_numpy()
    gate_bar = np.where(np.isnan(q.to_numpy()), False, gate_bar)

    bar_close_ns = (bars.index + pd.Timedelta("1min")).as_unit("ns").astype("int64").to_numpy()
    tick_ns = df.index.as_unit("ns").astype("int64").to_numpy()
    pos = np.searchsorted(bar_close_ns, tick_ns, side="right") - 1
    valid = pos >= 0
    gate = np.zeros(len(df), dtype=bool)
    gate[valid] = gate_bar[pos[valid]]
    return gate
