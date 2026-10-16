"""Giai đoạn 2-3: backtest chiến lược từ tín hiệu, có phí, thuế và ràng buộc T+2.

Chạy: python -m src.backtest.run --strategy buy_hold|ma_cross|model
"""
from __future__ import annotations

import pandas as pd


def simulate(prices: pd.DataFrame, signals: pd.Series, costs: dict) -> pd.DataFrame:
    """Mô phỏng lệnh theo tín hiệu, trả về equity curve và danh sách lệnh. TODO."""
    raise NotImplementedError


def metrics(equity: pd.Series, trades: pd.DataFrame) -> dict:
    """total_return, cagr, max_drawdown, sharpe, win_rate, n_trades. TODO."""
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit("TODO")
