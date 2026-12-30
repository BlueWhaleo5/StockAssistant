"""Giai đoạn 2-3: backtest chiến lược từ tín hiệu, có phí, thuế và ràng buộc T+2.

Chạy: python -m src.backtest.run                      (baseline: buy_hold và ma_cross, ghi reports/baseline.json)
      python -m src.backtest.run --strategy ma_cross  (chỉ một chiến lược, không ghi file)

Quy ước mô phỏng (một mã, dồn toàn bộ vốn vào một vị thế):
- Tín hiệu ngày t được biết sau khi đóng cửa ngày t, lệnh khớp ở giá mở cửa phiên t+1.
- Mua: trừ fee_per_side. Bán: trừ fee_per_side + sell_tax.
- Chỉ bán khi đã giữ ít nhất min_hold_days phiên (T+2), kể cả khi tín hiệu tắt sớm hơn.
- Vị thế còn mở ở phiên cuối được đóng tại giá đóng cửa, có tính phí, để mọi lệnh đều có kết quả.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.utils.logging import get_logger

log = get_logger(__name__)
TRADING_DAYS = 250
STRATEGIES = ["buy_hold", "ma_cross"]


def simulate(prices: pd.DataFrame, signals: pd.Series, costs: dict) -> tuple[pd.Series, pd.DataFrame]:
    """Mô phỏng lệnh theo tín hiệu. Trả về (equity theo ngày, bắt đầu từ 1.0; danh sách lệnh)."""
    prices = prices.sort_values("date").reset_index(drop=True)
    sig = signals.reindex(pd.DatetimeIndex(prices["date"])).fillna(0).astype(bool).to_numpy()
    opens, closes = prices["open"].to_numpy(), prices["close"].to_numpy()
    buy_cost = costs["fee_per_side"] + costs.get("open_slippage", 0)
    sell_cost = buy_cost + costs["sell_tax"]
    min_hold = costs["min_hold_days"]

    cash, shares, entry_i = 1.0, 0.0, -1
    equity = np.empty(len(prices))
    trades = []

    def close_trade(i: int, price: float) -> None:
        nonlocal cash, shares
        entry_value = trades[-1]["entry_value"]
        cash = shares * price * (1 - sell_cost)
        shares = 0.0
        trades[-1].update(exit_date=prices.at[i, "date"], exit_price=price,
                          net_return=cash / entry_value - 1)

    available = 0
    for i in range(len(prices)):
        if i > 0:
            if shares == 0 and sig[i - 1] and i >= available:
                trades.append({"entry_date": prices.at[i, "date"], "entry_price": opens[i],
                               "entry_value": cash})
                shares, cash, entry_i = cash * (1 - buy_cost) / opens[i], 0.0, i
            elif shares > 0 and not sig[i - 1] and i - entry_i >= min_hold:
                close_trade(i, opens[i])
                available = i + costs.get("cash_delay", 0)
        equity[i] = cash + shares * closes[i]

    if shares > 0:
        close_trade(len(prices) - 1, closes[-1])
        equity[-1] = cash

    trade_df = pd.DataFrame(trades, columns=["entry_date", "entry_price", "exit_date",
                                             "exit_price", "net_return", "entry_value"])
    return (pd.Series(equity, index=pd.DatetimeIndex(prices["date"]), name="equity"),
            trade_df.drop(columns="entry_value"))


def metrics(equity: pd.Series, trades: pd.DataFrame) -> dict:
    """total_return, cagr, max_drawdown (số dương, 0.15 = giảm 15%), sharpe, win_rate, n_trades."""
    daily = equity.pct_change().dropna()
    years = (equity.index[-1] - equity.index[0]).days / 365.25
    total = equity.iloc[-1] / equity.iloc[0] - 1
    drawdown = 1 - equity / equity.cummax()
    std = daily.std()
    return {
        "total_return": float(total),
        "cagr": float((1 + total) ** (1 / years) - 1) if years > 0 else 0.0,
        "max_drawdown": float(drawdown.max()),
        "sharpe": float(daily.mean() / std * np.sqrt(TRADING_DAYS)) if std > 0 else 0.0,
        "win_rate": float((trades["net_return"] > 0).mean()) if len(trades) else 0.0,
        "n_trades": int(len(trades)),
    }


def buy_hold_signals(prices: pd.DataFrame) -> pd.Series:
    return pd.Series(1, index=pd.DatetimeIndex(prices["date"]))


def ma_cross_signals(prices: pd.DataFrame, fast: int = 20, slow: int = 50) -> pd.Series:
    """Giữ khi MA20 > MA50, đứng ngoài khi ngược lại."""
    close = prices.set_index("date")["close"]
    return (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(int)


SIGNALS = {"buy_hold": buy_hold_signals, "ma_cross": ma_cross_signals}


def run_strategy(prices: pd.DataFrame, strategy: str, costs: dict) -> dict:
    equity, trades = simulate(prices, SIGNALS[strategy](prices), costs)
    return metrics(equity, trades)


def _print_table(results: dict[str, dict[str, dict]]) -> None:
    print(f"\n{'Mã':<9}{'Chiến lược':<11}{'Tổng':>9}{'CAGR':>8}{'MaxDD':>8}"
          f"{'Sharpe':>8}{'Thắng':>8}{'Lệnh':>6}")
    for symbol, by_strategy in results.items():
        for name, m in by_strategy.items():
            print(f"{symbol:<9}{name:<11}{m['total_return']:>9.1%}{m['cagr']:>8.1%}"
                  f"{m['max_drawdown']:>8.1%}{m['sharpe']:>8.2f}{m['win_rate']:>8.0%}{m['n_trades']:>6}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backtest chiến lược")
    parser.add_argument("--strategy", choices=["baseline", *STRATEGIES, "model"], default="baseline")
    args = parser.parse_args()
    if args.strategy == "model":
        raise SystemExit("TODO Giai đoạn 3: backtest tín hiệu mô hình")

    s = get_settings()
    costs, raw = s["costs"], get_path("raw")
    strategies = STRATEGIES if args.strategy == "baseline" else [args.strategy]

    results: dict[str, dict[str, dict]] = {}
    for symbol in s["market"]["symbols"]:
        prices = pd.read_parquet(raw / f"{symbol}.parquet")
        results[symbol] = {name: run_strategy(prices, name, costs) for name in strategies}

    # Chỉ số không giao dịch trực tiếp được: mua và giữ không phí, dùng làm mốc so sánh.
    index = s["market"]["index"]
    index_prices = pd.read_parquet(raw / f"{index}.parquet")
    no_costs = {"fee_per_side": 0.0, "sell_tax": 0.0, "min_hold_days": 0}
    results[index] = {"buy_hold": run_strategy(index_prices, "buy_hold", no_costs)}
    _print_table(results)

    if args.strategy == "baseline":
        out = get_path("reports") / "baseline.json"
        report = {
            "generated_at": pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds"),
            "period": [f"{index_prices['date'].min():%Y-%m-%d}", f"{index_prices['date'].max():%Y-%m-%d}"],
            "costs": costs,
            "results": results,
        }
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        log.info("Đã ghi %s", out)


if __name__ == "__main__":
    main()
