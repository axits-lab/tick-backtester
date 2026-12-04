"""Tick data loading + integrity checks for XAUUSD.

Data reality (see knowledge/SYNTHESIS.md):
- per-tick `volume` is 0 (quote ticks) -> never used for anything.
- `bid`/`ask` are REAL per-tick quotes -> the cost model fills on these.
- gold is OTC with a weekend gap + short daily maintenance breaks; we segment
  the stream on time gaps so rolling features never blend across a dead market.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# Symbol spec (data/XAUUSD_meta.csv): 1 lot = 100 oz, point = 0.01, $1/point/lot.
# => dollars per lot for a price move dP  ==  dP * 100.
CONTRACT_OZ: float = 100.0
GAP_SPLIT_MS: int = 120_000  # >2 min without a tick starts a new segment.


@dataclass
class TickData:
    df: pd.DataFrame          # DatetimeIndex, columns: bid, ask, mid, spread, segment
    time_ms: np.ndarray       # int64 epoch ms
    bid: np.ndarray
    ask: np.ndarray
    mid: np.ndarray
    spread: np.ndarray
    segment: np.ndarray       # int segment id, increments across market gaps

    def __len__(self) -> int:
        return len(self.df)


def load_ticks(path: str | Path) -> TickData:
    path = Path(path)
    cols = ["time_msc", "bid", "ask"]
    if path.suffix == ".parquet":
        df = pd.read_parquet(path, columns=cols, engine="pyarrow")
    else:
        df = pd.read_csv(path, usecols=cols)
    df = df.sort_values("time_msc", kind="stable").reset_index(drop=True)

    time_ms = df["time_msc"].to_numpy(dtype=np.int64)
    bid = df["bid"].to_numpy(dtype=np.float64)
    ask = df["ask"].to_numpy(dtype=np.float64)
    mid = (bid + ask) * 0.5
    spread = ask - bid

    _validate(time_ms, spread)

    gap = np.empty(len(time_ms), dtype=np.int64)
    gap[0] = 0
    gap[1:] = np.diff(time_ms)
    segment = np.cumsum(gap > GAP_SPLIT_MS).astype(np.int64)

    idx = pd.to_datetime(time_ms, unit="ms")
    out = pd.DataFrame(
        {"bid": bid, "ask": ask, "mid": mid, "spread": spread, "segment": segment},
        index=idx,
    )
    return TickData(out, time_ms, bid, ask, mid, spread, segment)


def _validate(time_ms: np.ndarray, spread: np.ndarray) -> None:
    if not np.all(np.diff(time_ms) >= 0):
        raise ValueError("timestamps not monotonic after sort")
    if np.any(spread < 0):
        raise ValueError(f"{int((spread < 0).sum())} ticks with negative spread (bad quotes)")
    if np.any(~np.isfinite(spread)):
        raise ValueError("non-finite spread")


def time_split(td: TickData, is_frac: float = 0.70) -> tuple[np.ndarray, np.ndarray]:
    """Time-ordered index split. Returns (is_idx, oos_idx) integer positions.

    method-armor: first `is_frac` is in-sample (tune here), the remainder is the
    frozen out-of-sample set touched exactly once.
    """
    n = len(td)
    cut = int(n * is_frac)
    return np.arange(0, cut), np.arange(cut, n)
