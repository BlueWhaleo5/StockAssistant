"""Bài 15.1: RankIC bằng SQL so với pandas.

Phần 1: dữ liệu giả có giá trị trùng và ngày thiếu mã, SQL và pandas phải cho cùng kết quả.
Phần 2: dữ liệu thật trong data/stock.db (mở CHỈ ĐỌC).
Chạy: .venv\Scripts\python.exe docs\handbook\exercises\bt12_sql_rankic.py
"""
import _setup  # noqa: F401
import sqlite3

import numpy as np
import pandas as pd

from src.paper.live import live_ic
from src.storage.db import SCHEMA
from src.storage.queries import run

# ---- Phần 1: dữ liệu giả
rng = np.random.default_rng(0)
conn = sqlite3.connect(":memory:")
conn.executescript(SCHEMA)
rows = []
for i, d in enumerate(pd.bdate_range("2026-01-05", periods=8)):
    n = 6 if i == 3 else 40                                   # ngày thứ 4 chỉ có 6 mã: dưới ngưỡng 10
    prob, ret = rng.random(n), np.round(rng.normal(0, 0.05, n), 2)
    ret[:6] = 0.0                                             # nhiều lợi nhuận bằng 0 → nhiều giá trị trùng hạng
    rows += [(f"{d:%Y-%m-%d}", f"S{j}", float(prob[j]), 0, "v1", float(ret[j])) for j in range(n)]
conn.executemany("INSERT INTO predictions VALUES (?, ?, ?, ?, ?, ?)", rows)
sql = run("live_ic", conn).set_index("trade_date")["rank_ic"]
ref = live_ic(conn)["series"]
print(f"Dữ liệu giả: SQL {len(sql)} ngày, pandas {len(ref)} ngày; chênh lệch lớn nhất {abs(sql - ref).max():.2e}")

# ---- Phần 2: dữ liệu thật, chỉ đọc
real = sqlite3.connect("file:data/stock.db?mode=ro", uri=True)
out = run("live_ic", real)
print(f"\nDữ liệu thật: {len(out)} ngày đã có kết quả thật để tính RankIC")
print(out.to_string(index=False) if len(out) else "(chưa có)")
print("\nKết quả theo tuần (SQL):")
print(run("equity_weekly", real, start_capital=10_000_000).round(4).tail(6).to_string(index=False))
