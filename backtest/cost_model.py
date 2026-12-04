"""Execution / cost model -- the heart of an honest scalping backtest.

method-armor: "at our timescale the cost model IS the strategy." We NEVER fill on
mid. Longs enter at the REAL ask and exit at the REAL bid; shorts the reverse.
A fixed slippage buffer is added to every fill, on the adverse side.

Price->money: dollars per lot = price_pnl * CONTRACT_OZ (100 oz). At 1 lot this
number equals the move measured in cents of gold (a 0.28 spread == 28c == $28/lot).
"""
from __future__ import annotations

from data_loader import CONTRACT_OZ

DEFAULT_SLIPPAGE: float = 0.03   # per side, in price ($0.03 = 3 cents), configurable.


def long_entry_price(ask: float, slip: float) -> float:
    return ask + slip            # pay the offer, worse by slippage


def long_exit_price(bid: float, slip: float) -> float:
    return bid - slip            # hit the bid, worse by slippage


def short_entry_price(bid: float, slip: float) -> float:
    return bid - slip


def short_exit_price(ask: float, slip: float) -> float:
    return ask + slip


def trade_pnl_price(side: int, entry_fill: float, exit_fill: float) -> float:
    """Net PnL in PRICE units (already includes spread + slippage via fills)."""
    return (exit_fill - entry_fill) if side > 0 else (entry_fill - exit_fill)


def to_dollars(price_pnl: float, lot: float = 1.0) -> float:
    return price_pnl * CONTRACT_OZ * lot


def gross_pnl_price(side: int, entry_mid: float, exit_mid: float) -> float:
    """Reference-only mid-to-mid PnL (NO costs) to quantify the cost drag."""
    return (exit_mid - entry_mid) if side > 0 else (entry_mid - exit_mid)
