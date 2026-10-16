"""Nguồn KBS (KB Securities), API công khai mà vnstock từng dùng.

Đặc điểm đã biết:
- Giá cổ phiếu trả về theo đồng, chỉ số theo điểm.
- Phiên mới nhất có thể xuất hiện hai dòng; dòng sau trong phản hồi là bản đã chốt.
- KBS điều chỉnh ngược giá quá khứ khi có cổ tức hoặc tách cổ phiếu.
"""
from __future__ import annotations

import pandas as pd

from src.data.sources._http import request_json

BASE = "https://kbbuddywts.kbsec.com.vn/iis-server/investment"


def fetch_daily(symbol: str, start: pd.Timestamp, end: pd.Timestamp, is_index: bool) -> pd.DataFrame:
    kind = "index" if is_index else "stocks"
    payload = request_json("GET", f"{BASE}/{kind}/{symbol}/data_day",
                           params={"sdate": start.strftime("%d-%m-%Y"),
                                   "edate": end.strftime("%d-%m-%Y")})
    rows = (payload or {}).get("data_day") or []
    df = pd.DataFrame(rows, columns=["t", "o", "h", "l", "c", "v"])
    df["t"] = pd.to_datetime(df["t"])
    return df
