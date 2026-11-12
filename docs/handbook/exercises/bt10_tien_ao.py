"""Bài 10.1: Đọc sổ tiền ảo và RankIC thực tế từ data/stock.db.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt10_tien_ao.py
"""
import _setup  # noqa: F401
import sqlite3

import pandas as pd

from src.paper.live import live_ic

conn = sqlite3.connect("data/stock.db")
equity = pd.read_sql("SELECT portfolio, date, equity, cash, positions, in_market FROM paper_equity ORDER BY date", conn)
for name, g in equity.groupby("portfolio"):
    first, last = g.iloc[0], g.iloc[-1]
    peak = g["equity"].cummax()
    print(f"{name:<9} {first['date']} → {last['date']}: {last['equity']:,.0f} đ "
          f"({last['equity'] / first['equity'] - 1:+.2%}), MaxDD {(g['equity'] / peak - 1).min():.2%}, "
          f"đang giữ {int(last['positions'])} mã, tiền mặt {last['cash']:,.0f} đ")

fills = pd.read_sql("SELECT portfolio, date, symbol, side, shares, price, fees FROM paper_fills ORDER BY id", conn)
print(f"\nSố lệnh đã khớp: {len(fills)}")
print(fills.tail(10).to_string(index=False))

ic = live_ic(conn)
if ic["days"] == 0:
    print("\nChưa có dự đoán nào đủ 10 phiên để tính RankIC thực tế.")
else:
    print(f"\nRankIC thực tế: {ic['mean']:+.3f} trên {ic['days']} ngày, dương {ic['positive']:.0%} số ngày "
          f"(kiểm chứng ngoài mẫu: khoảng +0,04)")
