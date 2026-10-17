"""Giai đoạn 2: tạo đặc trưng và nhãn.

Quy tắc bắt buộc: đặc trưng tại ngày t chỉ được dùng dữ liệu đến hết ngày t.
Nhãn (label) là thứ duy nhất được nhìn về tương lai.

Chạy: python -m src.features.build
Đầu ra: data/processed/features.parquet (một bảng dài: date, symbol, feature..., label)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.utils.logging import get_logger

log = get_logger(__name__)

FEATURES = [
    "ret_1", "ret_5", "ret_20",
    "close_ma20", "close_ma50", "ma20_ma50",
    "rsi14", "macd_hist",
    "volatility20", "volume_ratio20",
    "rel_ret_5",
]


def clean_ohlc(df: pd.DataFrame) -> pd.DataFrame:
    """Nới high/low để bao open/close (sửa 11 dòng lỗi nhỏ từ nguồn, xem Nhật ký quyết định)."""
    df = df.copy()
    prices = df[["open", "high", "low", "close"]]
    df["high"] = prices.max(axis=1)
    df["low"] = prices.min(axis=1)
    return df


def _rsi(close: pd.Series, window: int = 14) -> pd.Series:
    """RSI kiểu Wilder. ewm(adjust=False) là đệ quy từ đầu chuỗi nên không nhìn về tương lai."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / window, adjust=False, min_periods=window).mean()
    return 100 - 100 / (1 + gain / loss)


def _macd_hist(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.Series:
    macd = (close.ewm(span=fast, adjust=False, min_periods=fast).mean()
            - close.ewm(span=slow, adjust=False, min_periods=slow).mean())
    return macd - macd.ewm(span=signal, adjust=False, min_periods=signal).mean()


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Lợi suất 1/5/20, MA20/MA50, RSI14, MACD, volatility20, volume_ratio20 cho một mã đã sắp xếp theo ngày."""
    df = df.copy()
    close = df["close"]
    df["ret_1"] = close.pct_change()
    df["ret_5"] = close.pct_change(5)
    df["ret_20"] = close.pct_change(20)

    ma20 = close.rolling(20).mean()
    ma50 = close.rolling(50).mean()
    df["close_ma20"] = close / ma20 - 1
    df["close_ma50"] = close / ma50 - 1
    df["ma20_ma50"] = ma20 / ma50 - 1

    df["rsi14"] = _rsi(close)
    df["macd_hist"] = _macd_hist(close) / close   # chia giá để so sánh được giữa các mã khi train chung
    df["volatility20"] = df["ret_1"].rolling(20).std()
    df["volume_ratio20"] = df["volume"] / df["volume"].rolling(20).mean()
    return df


def add_relative_to_index(df: pd.DataFrame, index_df: pd.DataFrame) -> pd.DataFrame:
    """Lợi suất 5 phiên của mã trừ lợi suất 5 phiên của VN-Index cùng ngày."""
    idx = index_df[["date"]].assign(index_ret_5=index_df["close"].pct_change(5))
    out = df.merge(idx, on="date", how="left")
    out["rel_ret_5"] = out["ret_5"] - out["index_ret_5"]
    return out.drop(columns="index_ret_5")


def add_label(df: pd.DataFrame, horizon: int, threshold: float) -> pd.DataFrame:
    """label = 1 nếu close[t+horizon] / close[t] - 1 > threshold; NaN ở horizon phiên cuối."""
    df = df.copy()
    fwd = df["close"].shift(-horizon) / df["close"] - 1
    df["label"] = (fwd > threshold).astype("float64").where(fwd.notna())
    return df


def build_features(prices: dict[str, pd.DataFrame], index_df: pd.DataFrame,
                   horizon: int, threshold: float) -> pd.DataFrame:
    """Ghép mọi mã thành bảng dài, bỏ các phiên khởi động chưa đủ dữ liệu cho đặc trưng."""
    parts = []
    for symbol, df in prices.items():
        df = clean_ohlc(df.sort_values("date").reset_index(drop=True))
        df = add_indicators(df)
        df = add_relative_to_index(df, index_df.sort_values("date").reset_index(drop=True))
        df = add_label(df, horizon, threshold)
        df.insert(1, "symbol", symbol)
        df[FEATURES] = df[FEATURES].replace([np.inf, -np.inf], np.nan)   # phòng nguồn trả giá 0 làm lợi suất ra inf
        parts.append(df[["date", "symbol", *FEATURES, "label"]].dropna(subset=FEATURES))
    return pd.concat(parts).sort_values(["date", "symbol"]).reset_index(drop=True)


def main() -> None:
    s = get_settings()
    raw = get_path("raw")
    symbols, index = s["market"]["symbols"], s["market"]["index"]
    missing = [sym for sym in [*symbols, index] if not (raw / f"{sym}.parquet").exists()]
    if missing:
        raise SystemExit(f"Thiếu dữ liệu {', '.join(missing)}. Chạy trước: python -m src.data.fetch")

    prices = {sym: pd.read_parquet(raw / f"{sym}.parquet") for sym in symbols}
    index_df = pd.read_parquet(raw / f"{index}.parquet")
    features = build_features(prices, index_df, s["target"]["horizon_days"], s["target"]["threshold"])

    out = get_path("processed") / "features.parquet"
    features.to_parquet(out, index=False)
    labelled = features["label"].dropna()
    log.info("Đã ghi %d dòng (%d mã, %s → %s) vào %s", len(features), features["symbol"].nunique(),
             f"{features['date'].min():%Y-%m-%d}", f"{features['date'].max():%Y-%m-%d}", out)
    log.info("Tỉ lệ nhãn 1: %.1f%% trên %d dòng có nhãn", labelled.mean() * 100, len(labelled))


if __name__ == "__main__":
    main()
