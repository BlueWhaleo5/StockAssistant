"""Nguồn VCI (Vietcap), API biểu đồ và bảng giá công khai.

Đặc điểm đã biết:
- Thời gian là Unix timestamp (giây).
- Khối lượng VN-Index của VCI có gồm giao dịch thoả thuận nên có thể lệch KBS.
- VCI trả cả những ngày mã không có giao dịch (mã kém thanh khoản), KBS thì không.
- Danh sách mã (getAll) gồm cả mã đã huỷ niêm yết (board = DELISTED) nhưng không
  cho biết sàn cũ; trạng thái giao dịch (getList) chỉ là ảnh chụp hiện tại.
"""
from __future__ import annotations

import random
from zoneinfo import ZoneInfo

import pandas as pd

from src.data.sources._http import request_json

BASE = "https://trading.vietcap.com.vn/api"
VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _headers() -> dict:
    device = f"{random.getrandbits(64):016x}"
    return {"Referer": "https://trading.vietcap.com.vn/", "Origin": "https://trading.vietcap.com.vn/",
            "Device-Id": device, "Cookie": f"device_id={device}"}


def fetch_daily(symbol: str, start: pd.Timestamp, end: pd.Timestamp, is_index: bool) -> pd.DataFrame:
    sessions = len(pd.bdate_range(start, end)) + 1
    to_ts = int((end + pd.Timedelta(days=1)).tz_localize(VN_TZ).timestamp())
    payload = request_json("POST", f"{BASE}/chart/OHLCChart/gap-chart", _headers(),
                           json={"timeFrame": "ONE_DAY", "symbols": [symbol],
                                 "to": to_ts, "countBack": sessions})
    if isinstance(payload, dict):
        payload = payload.get("data")
    series = payload[0] if payload else {}
    df = pd.DataFrame({k: series.get(k) or [] for k in ["t", "o", "h", "l", "c", "v"]})
    df["t"] = (pd.to_datetime(pd.to_numeric(df["t"]), unit="s", utc=True)
               .dt.tz_convert(VN_TZ).dt.tz_localize(None))
    return df


def list_symbols() -> pd.DataFrame:
    """Mọi mã VCI biết. Cột chính: symbol, type (STOCK/ETF/CW...), board (HSX/HNX/UPCOM/DELISTED...)."""
    payload = request_json("GET", f"{BASE}/price/symbols/getAll", _headers())
    return pd.DataFrame(payload or [])


def listing_info(symbols: list[str], batch: int = 200) -> pd.DataFrame:
    """Thông tin niêm yết hiện tại, gồm tradingStatus và listedShare, mỗi dòng một mã."""
    rows = []
    for i in range(0, len(symbols), batch):
        payload = request_json("POST", f"{BASE}/price/symbols/getList", _headers(),
                               json={"symbols": symbols[i:i + batch]})
        rows += [item.get("listingInfo") or {} for item in payload or []]
    return pd.DataFrame(rows)
