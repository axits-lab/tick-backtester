"""Exhaustion-reversion strategy v0 (<=4 free params).

Free params (the only knobs tuned in-sample):
  1. w_secs     -- fair-value anchor / std window (seconds)
  2. n_ticks    -- tick-flow imbalance window (ticks)
  3. z_thr      -- stretch threshold to fade
  4. atr_k      -- stop distance = atr_k * ATR beyond the entry extreme

Everything else is fixed at economically-motivated values (max hold, ADX 14/20,
winsor clip, imbalance confirm = opposing sign) to keep the trial surface small.

Entry (fade toward anchor A):
  SHORT if  z > +z_thr  AND exhaustion  AND imbalance < 0 (flow turning down)
  LONG  if  z < -z_thr  AND exhaustion  AND imbalance > 0 (flow turning up)
Exit: target = anchor A at entry; stop = atr_k*ATR beyond entry extreme;
      or max_hold_secs, whichever first.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from features import Features


@dataclass(frozen=True)
class Params:
    w_secs: int
    n_ticks: int
    z_thr: float
    atr_k: float
    max_hold_secs: int = 300      # fixed: 5-minute scalp cap
    slippage: float = 0.03        # cost param, not a strategy knob

    def label(self) -> str:
        return (f"W{self.w_secs}_N{self.n_ticks}_z{self.z_thr}"
                f"_k{self.atr_k}_slip{self.slippage}")


def entry_signals(f: Features, p: Params) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized boolean entry masks (long, short). Exits handled by the engine."""
    valid = f.warm & f.exhaustion & np.isfinite(f.atr)
    short = valid & (f.z > p.z_thr) & (f.imbalance < 0.0)
    long_ = valid & (f.z < -p.z_thr) & (f.imbalance > 0.0)
    return long_, short
