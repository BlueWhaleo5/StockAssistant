"""Điểm vào chung cho mọi nguồn dữ liệu giá.

get_daily() trả về DataFrame chuẩn: date, open, high, low, close, volume
- date: datetime64, đã chuẩn hoá về 00:00, tăng dần, không trùng
- giá cổ phiếu: nghìn đồng; chỉ số: điểm
"""
from __future__ import annotations

import pandas as pd

from src.data.sources import kbs, vci
from src.data.sources._http import SourceError
from src.utils.safety import check_symbol

COLUMNS = ["date", "open", "high", "low", "close", "volume"]
INDICES = frozenset({"VNINDEX", "HNXINDEX", "UPCOMINDEX", "VN30", "HNX30", "VN100"})
SOURCES = {"KBS": kbs.fetch_daily, "VCI": vci.fetch_daily}


class NoDataError(SourceError):
    """Nguồn trả về rỗng cho khoảng ngày yêu cầu (ví dụ cuối tuần, nghỉ lễ)."""


def get_daily(symbol: str, start, end, source: str = "KBS") -> pd.DataFrame:
    symbol = check_symbol(symbol)
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
    is_index = symbol in INDICES
    raw = SOURCES[source](symbol, start, end, is_index)

    df = raw.rename(columns=dict(zip(["t", "o", "h", "l", "c", "v"], COLUMNS)))
    df["date"] = df["date"].dt.normalize()
    df = df[(df["date"] >= start) & (df["date"] <= end)]
    if df.empty:
        raise NoDataError(f"{source}: không có dữ liệu {symbol} từ {start:%Y-%m-%d} đến {end:%Y-%m-%d}")

    # Giữ dòng xuất hiện sau cùng cho mỗi ngày (bản đã chốt), trước khi sắp xếp.
    df = df.drop_duplicates("date", keep="last").copy()
    for col in COLUMNS[1:]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    price_cols = ["open", "high", "low", "close"]
    if not is_index:
        df[price_cols] = df[price_cols] / 1000
    df[price_cols] = df[price_cols].round(2)
    df["volume"] = df["volume"].fillna(0).astype("int64")
    df = df.sort_values("date").reset_index(drop=True)[COLUMNS]
    _sanity(df, symbol, source, end)
    return df


def _sanity(df: pd.DataFrame, symbol: str, source: str, end: pd.Timestamp) -> None:
    """Chặn dữ liệu vô lý trước khi ghi đĩa (nguồn lỗi hoặc bị giả mạo); lỗi thì thử nguồn khác."""
    price = df[["open", "high", "low", "close"]]
    problems = []
    if df["date"].isna().any() or df["date"].max() > end + pd.Timedelta(days=1):
        problems.append("ngày thiếu hoặc ở tương lai")
    if (price <= 0).any().any() or (df["volume"] < 0).any():
        problems.append("giá ≤ 0 hoặc khối lượng âm")
    if (price.isna().all(axis=1)).any():
        problems.append("phiên không có giá")
    # Dữ liệu thật có lác đác phiên high/low lệch (≤1,2% số phiên); chỉ chặn khi lệch hàng loạt.
    tol = 1.001
    odd = ((df["high"] * tol < df[["open", "close", "low"]].max(axis=1)) |
           (df["low"] > df[["open", "close", "high"]].min(axis=1) * tol))
    if odd.sum() >= 3 and odd.mean() > 0.05:
        problems.append(f"{odd.sum()} phiên high/low mâu thuẫn với open/close")
    if problems:
        raise SourceError(f"{source}: dữ liệu {symbol} bất thường – {'; '.join(problems)}")
