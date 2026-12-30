"""SQLite lưu lịch sử chạy, dự đoán và paper trading."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager

from src.config import get_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    status      TEXT NOT NULL,          -- running | success | failed | skipped
    message     TEXT
);
CREATE TABLE IF NOT EXISTS predictions (
    trade_date   TEXT NOT NULL,          -- ngày dữ liệu dùng để dự đoán
    symbol       TEXT NOT NULL,
    probability  REAL NOT NULL,          -- tên cũ, rank_* lưu điểm xếp hạng, không phải xác suất
    signal       INTEGER NOT NULL,       -- 1 = mua, 0 = đứng ngoài
    model_version TEXT NOT NULL,
    actual_return REAL,                  -- điền sau horizon_days phiên
    PRIMARY KEY (trade_date, symbol, model_version)
);
CREATE TABLE IF NOT EXISTS paper_trades (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    symbol      TEXT NOT NULL,
    entry_date  TEXT NOT NULL,
    entry_price REAL NOT NULL,
    exit_date   TEXT,
    exit_price  REAL,
    net_return  REAL                     -- đã trừ phí và thuế
);
CREATE TABLE IF NOT EXISTS paper_state (
    portfolio   TEXT PRIMARY KEY,        -- tên danh mục ảo
    updated_at  TEXT NOT NULL,
    state_json  TEXT NOT NULL            -- Book.to_dict()
);
CREATE TABLE IF NOT EXISTS paper_equity (
    portfolio   TEXT NOT NULL,
    date        TEXT NOT NULL,
    equity      REAL NOT NULL,           -- đồng, theo giá đóng cửa
    cash        REAL NOT NULL,
    positions   INTEGER NOT NULL,
    in_market   INTEGER NOT NULL,
    PRIMARY KEY (portfolio, date)
);
CREATE TABLE IF NOT EXISTS paper_fills (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    portfolio   TEXT NOT NULL,
    date        TEXT NOT NULL,
    symbol      TEXT NOT NULL,
    side        TEXT NOT NULL,           -- buy | sell
    shares      INTEGER NOT NULL,
    price       REAL NOT NULL,           -- nghìn đồng
    value       REAL NOT NULL,           -- đồng, chưa phí
    fees        REAL NOT NULL,           -- phí + thuế + trượt giá, đồng
    net_return  REAL,                    -- lệnh bán: lợi nhuận ròng của vị thế
    entry_date  TEXT
);
"""


@contextmanager
def connect():
    conn = sqlite3.connect(get_path("database"))
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)


if __name__ == "__main__":
    init_db()
    print(f"Đã khởi tạo database tại {get_path('database')}")
