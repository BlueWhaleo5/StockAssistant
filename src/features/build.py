"""Giai đoạn 2: tạo đặc trưng và nhãn.

Quy tắc bắt buộc: đặc trưng tại ngày t chỉ được dùng dữ liệu đến hết ngày t.
Nhãn (label) là thứ duy nhất được nhìn về tương lai.

Chạy: python -m src.features.build
Đầu ra: data/processed/features.parquet (một bảng dài: date, symbol, feature..., label)
"""
from __future__ import annotations

import pandas as pd


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Lợi suất 1/5/20, MA20/MA50, RSI14, MACD, volatility20, volume_ratio20. TODO."""
    raise NotImplementedError


def add_relative_to_index(df: pd.DataFrame, index_df: pd.DataFrame) -> pd.DataFrame:
    """Lợi suất của mã trừ lợi suất VN-Index cùng kỳ. TODO."""
    raise NotImplementedError


def add_label(df: pd.DataFrame, horizon: int, threshold: float) -> pd.DataFrame:
    """label = 1 nếu close[t+horizon] / close[t] - 1 > threshold. TODO."""
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit("TODO: đọc data/raw, tạo đặc trưng, ghi data/processed/features.parquet")
