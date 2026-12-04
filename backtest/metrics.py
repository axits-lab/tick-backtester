"""Honest performance metrics. Every number is NET of real spread + slippage.

We report gross (mid-to-mid) ONLY to quantify how much friction drags -- never as
a headline (method-armor: never anchor on a mid-price result).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np

from data_loader import CONTRACT_OZ
from engine import Trade

SECS_PER_YEAR: float = 365.25 * 24 * 3600


@dataclass
class Metrics:
    n_trades: int
    net_exp_price: float      # mean net PnL per trade in price ($ of gold)
    net_exp_cents: float      # = price * 100 (cents of gold)
    net_exp_usd_lot: float    # = price * 100 (dollars per 1.0 lot)
    gross_exp_price: float
    cost_drag_price: float    # gross - net, per trade (price)
    cost_drag_cents: float
    win_rate: float
    avg_win_usd: float
    avg_loss_usd: float
    profit_factor: float
    sharpe_per_trade: float
    sharpe_annual: float
    max_drawdown_usd: float
    total_net_usd: float
    avg_hold_secs: float
    pct_target: float
    pct_stop: float
    pct_maxhold: float

    def as_row(self) -> dict:
        return asdict(self)


def compute(trades: list[Trade], span_secs: float, lot: float = 1.0,
            contract: float = CONTRACT_OZ) -> Metrics:
    if not trades:
        return _empty()

    net_p = np.array([t.pnl_price for t in trades])
    gross_p = np.array([t.gross_price for t in trades])
    usd = net_p * contract * lot
    holds = np.array([t.hold_secs for t in trades])
    reasons = [t.reason for t in trades]

    wins = usd[usd > 0]
    losses = usd[usd < 0]
    gross_profit = wins.sum()
    gross_loss = -losses.sum()

    sd = usd.std(ddof=1) if len(usd) > 1 else 0.0
    sharpe_pt = float(usd.mean() / sd) if sd > 0 else 0.0
    trades_per_year = len(trades) / span_secs * SECS_PER_YEAR if span_secs > 0 else 0.0
    sharpe_ann = sharpe_pt * float(np.sqrt(trades_per_year)) if trades_per_year > 0 else 0.0

    equity = np.cumsum(usd)
    peak = np.maximum.accumulate(equity)
    max_dd = float((peak - equity).max()) if len(equity) else 0.0

    n = len(trades)
    return Metrics(
        n_trades=n,
        net_exp_price=float(net_p.mean()),
        net_exp_cents=float(net_p.mean() * 100),
        net_exp_usd_lot=float(usd.mean()),
        gross_exp_price=float(gross_p.mean()),
        cost_drag_price=float(gross_p.mean() - net_p.mean()),
        cost_drag_cents=float((gross_p.mean() - net_p.mean()) * 100),
        win_rate=float((usd > 0).mean()),
        avg_win_usd=float(wins.mean()) if len(wins) else 0.0,
        avg_loss_usd=float(losses.mean()) if len(losses) else 0.0,
        profit_factor=float(gross_profit / gross_loss) if gross_loss > 0 else float("inf"),
        sharpe_per_trade=sharpe_pt,
        sharpe_annual=sharpe_ann,
        max_drawdown_usd=max_dd,
        total_net_usd=float(usd.sum()),
        avg_hold_secs=float(holds.mean()),
        pct_target=float(np.mean([r == "target" for r in reasons])),
        pct_stop=float(np.mean([r == "stop" for r in reasons])),
        pct_maxhold=float(np.mean([r == "maxhold" for r in reasons])),
    )


def _empty() -> Metrics:
    return Metrics(0, *([0.0] * 18))
