"""Feature engineering for the exhaustion-reversion strategy.

All features are causal (use only past/current information). The two params that
change feature values -- anchor/std window `W` and imbalance window `N` -- are
strategy free params, so features are recomputed per (W, N) grid point.

Signals implemented (faithful to knowledge/*.md):
- Fair-value anchor A = rolling mean of mid over a time window W (time-based ->
  gap-safe: a "last W seconds" window never reaches across the weekend gap).
- Stretch z = (mid - A) / rolling_std(mid, W), winsorized.
- Tick-flow imbalance = net SIGNED TICK COUNT over last N ticks / N in [-1, 1]
  (volume is 0, so we sign by change in mid: +1 uptick, -1 downtick, 0 flat).
- ADX(14) on 1-min mid bars + exhaustion filter (ADX>meanADX AND dADX<=0),
  broadcast to ticks using only COMPLETED bars (no look-ahead). ATR(14) too.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from data_loader import TickData

WINSOR_Z: float = 5.0        # fixed (not a free param): clip extreme z outliers.
ADX_N: int = 14              # Wilder standard.
ADX_MEAN_M: int = 20         # regime window.
BAR: str = "1min"


@dataclass
class Features:
    anchor: np.ndarray        # fair-value A per tick
    z: np.ndarray             # winsorized stretch
    imbalance: np.ndarray     # signed-tick-count imbalance in [-1, 1]
    exhaustion: np.ndarray    # bool: momentum strong but rolling over
    atr: np.ndarray           # ATR from last completed 1-min bar
    warm: np.ndarray          # bool: enough history in this segment to trade


def build_features(td: TickData, w_secs: int, n_ticks: int) -> Features:
    df = td.df
    mid = td.mid

    anchor = df["mid"].rolling(f"{w_secs}s", min_periods=5).mean().to_numpy()
    sd = df["mid"].rolling(f"{w_secs}s", min_periods=5).std().to_numpy()
    with np.errstate(invalid="ignore", divide="ignore"):
        z = (mid - anchor) / sd
    z = np.clip(np.nan_to_num(z, nan=0.0, posinf=0.0, neginf=0.0), -WINSOR_Z, WINSOR_Z)

    imbalance = _tick_imbalance(mid, td.segment, n_ticks)
    exhaustion, atr = _bar_features(df)
    warm = _warmup_mask(td, w_secs, n_ticks)

    return Features(anchor=anchor, z=z, imbalance=imbalance,
                    exhaustion=exhaustion, atr=atr, warm=warm)


def _tick_imbalance(mid: np.ndarray, segment: np.ndarray, n: int) -> np.ndarray:
    d = np.empty_like(mid)
    d[0] = 0.0
    d[1:] = np.diff(mid)
    sign = np.sign(d)                     # +1 uptick / -1 downtick / 0 unchanged
    sign[segment != np.roll(segment, 1)] = 0.0   # no carry across a market gap
    s = pd.Series(sign)
    imb = s.rolling(n, min_periods=n).sum().to_numpy() / float(n)
    return np.nan_to_num(imb, nan=0.0)


def _bar_features(df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    bars = df["mid"].resample(BAR).ohlc().dropna()
    high, low, close = bars["high"], bars["low"], bars["close"]

    up = high.diff()
    dn = -low.diff()
    plus_dm = np.where((up > dn) & (up > 0), up, 0.0)
    minus_dm = np.where((dn > up) & (dn > 0), dn, 0.0)
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(),
                    (low - prev_close).abs()], axis=1).max(axis=1)

    atr = tr.ewm(alpha=1.0 / ADX_N, adjust=False).mean()
    plus_di = 100.0 * pd.Series(plus_dm, index=bars.index).ewm(
        alpha=1.0 / ADX_N, adjust=False).mean() / atr
    minus_di = 100.0 * pd.Series(minus_dm, index=bars.index).ewm(
        alpha=1.0 / ADX_N, adjust=False).mean() / atr
    dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0.0, np.nan)
    adx = dx.ewm(alpha=1.0 / ADX_N, adjust=False).mean()

    adx_mean = adx.rolling(ADX_MEAN_M, min_periods=ADX_MEAN_M).mean()
    d_adx = adx.diff()
    exh_bar = (adx > adx_mean) & (d_adx <= 0.0)

    # Bar known only at its close (bar_start + 1min). Stamp features at bar-close
    # time; each tick uses the latest COMPLETED bar (no look-ahead) via searchsorted.
    bar_close_ns = (bars.index + pd.Timedelta(BAR)).as_unit("ns").astype("int64").to_numpy()
    exh_bar_arr = np.nan_to_num(exh_bar.to_numpy(dtype=float), nan=0.0).astype(bool)
    atr_bar_arr = atr.to_numpy(dtype=np.float64)

    tick_ns = df.index.as_unit("ns").astype("int64").to_numpy()
    pos = np.searchsorted(bar_close_ns, tick_ns, side="right") - 1  # -1 => no completed bar
    valid = pos >= 0
    exhaustion = np.zeros(len(df), dtype=bool)
    atr_arr = np.full(len(df), np.nan, dtype=np.float64)
    exhaustion[valid] = exh_bar_arr[pos[valid]]
    atr_arr[valid] = atr_bar_arr[pos[valid]]
    return exhaustion, atr_arr


def _warmup_mask(td: TickData, w_secs: int, n_ticks: int) -> np.ndarray:
    """True where the tick has a full window of history within its own segment."""
    seg = td.segment
    t = td.time_ms
    n = len(t)
    pos = np.arange(n)
    is_start = np.empty(n, dtype=bool)
    is_start[0] = True
    is_start[1:] = seg[1:] != seg[:-1]
    seg_start_pos = np.maximum.accumulate(np.where(is_start, pos, 0))
    seg_start_t = np.maximum.accumulate(np.where(is_start, t, np.int64(-1)))
    time_ok = (t - seg_start_t) >= (w_secs * 1000)
    count_ok = (pos - seg_start_pos) >= n_ticks
    return time_ok & count_ok
