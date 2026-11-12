"""R1: thư viện yếu tố (factor) cho nghiên cứu, xem docs/RESEARCH_PLAN.md.

Mỗi yếu tố tại ngày t chỉ dùng dữ liệu đến hết ngày t. Phiên mã không giao dịch được điền theo lịch
(như bảng đặc trưng) để cửa sổ N phiên là N phiên thật của thị trường; chỉ xuất phiên có giao dịch.
Yếu tố được phép NaN (cửa sổ dài như 12 tháng); mỗi yếu tố được đánh giá trên các dòng có giá trị.

Quy ước dấu: FACTORS[name].sign là chiều kỳ vọng từ nghiên cứu (+1: giá trị cao tốt hơn). Phân tích
luôn báo cả chiều thực tế đo được.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.features.build import PRICE_UNIT, _rsi, clean_ohlc, fill_sessions


@dataclass(frozen=True)
class Factor:
    group: str
    description: str
    sign: int


FACTORS = {
    "mom_12_1": Factor("Quán tính giá", "Lợi nhuận 12 tháng, bỏ tháng gần nhất", +1),
    "mom_6_1": Factor("Quán tính giá", "Lợi nhuận 6 tháng, bỏ tháng gần nhất", +1),
    "mom_3": Factor("Quán tính giá", "Lợi nhuận 3 tháng", +1),
    "rev_1w": Factor("Đảo chiều", "Âm lợi nhuận 5 phiên", +1),
    "rev_1m": Factor("Đảo chiều", "Âm lợi nhuận 20 phiên", +1),
    "rsi_rev": Factor("Đảo chiều", "Âm RSI14", +1),
    "gap_rev": Factor("Đảo chiều", "Âm khoảng trống giá mở cửa hôm nay", +1),
    "low_vol": Factor("Rủi ro", "Âm độ lệch chuẩn lợi nhuận ngày 60 phiên", +1),
    "max_rev": Factor("Rủi ro", "Âm lợi nhuận ngày lớn nhất 20 phiên (tránh mã 'xổ số')", +1),
    "amihud": Factor("Thanh khoản", "Độ kém thanh khoản Amihud 20 phiên (|lợi nhuận| / tỷ đồng giao dịch)", +1),
    "liquidity": Factor("Thanh khoản", "log giá trị giao dịch trung bình 20 phiên", -1),
    "low_price": Factor("Giá", "Âm log giá (giá đã điều chỉnh cổ tức)", -1),
    "high_52w": Factor("Xu hướng", "Giá so với đỉnh 52 tuần", +1),
    "trend_ma50": Factor("Xu hướng", "Giá so với MA50", +1),
    "consistency": Factor("Xu hướng", "Tỉ lệ phiên tăng trong 120 phiên", +1),
    "value_spike": Factor("Dòng tiền", "Giá trị giao dịch hôm nay / TB 20 phiên trước", +1),
    "vol_trend": Factor("Dòng tiền", "Khối lượng TB 5 phiên / TB 60 phiên", +1),
}
FACTOR_NAMES = list(FACTORS)


def symbol_factors(df: pd.DataFrame) -> pd.DataFrame:
    """Yếu tố của một mã đã qua clean_ohlc và fill_sessions (cột traded)."""
    close, volume = df["close"], df["volume"]
    ret = close.pct_change()
    value = close * PRICE_UNIT * volume
    traded_value = value.where(df["traded"])
    out = pd.DataFrame({"date": df["date"], "traded": df["traded"]})
    out["mom_12_1"] = close.shift(20) / close.shift(250) - 1
    out["mom_6_1"] = close.shift(20) / close.shift(125) - 1
    out["mom_3"] = close / close.shift(60) - 1
    out["rev_1w"] = -(close / close.shift(5) - 1)
    out["rev_1m"] = -(close / close.shift(20) - 1)
    out["rsi_rev"] = -_rsi(close)
    out["gap_rev"] = -(df["open"] / close.shift(1) - 1)
    out["low_vol"] = -ret.rolling(60).std()
    out["max_rev"] = -ret.rolling(20).max()
    out["amihud"] = (ret.abs() / (traded_value / 1e9)).rolling(20, min_periods=10).mean()
    # 20 phiên liền không khớp lệnh (mã bị đình chỉ) → giá trị 0; để NaN thay vì log(0) = -inf kèm cảnh báo.
    avg_value = value.rolling(20).mean()
    out["liquidity"] = np.log(avg_value.where(avg_value > 0))
    out["low_price"] = -np.log(close.where(close > 0))
    out["high_52w"] = close / df["high"].rolling(250, min_periods=120).max() - 1
    out["trend_ma50"] = close / close.rolling(50).mean() - 1
    out["consistency"] = (ret > 0).astype(float).where(ret.notna()).rolling(120).mean()
    out["value_spike"] = value / value.shift(1).rolling(20).mean()
    out["vol_trend"] = volume.rolling(5).mean() / volume.rolling(60).mean()
    return out


def compute_factors(prices: dict[str, pd.DataFrame], calendar: pd.DatetimeIndex) -> pd.DataFrame:
    """Bảng dài (date, symbol, yếu tố...), chỉ phiên có giao dịch."""
    parts = []
    for symbol, df in prices.items():
        if df.empty:
            continue
        filled = fill_sessions(clean_ohlc(df.sort_values("date").reset_index(drop=True)), calendar)
        f = symbol_factors(filled)
        f.insert(1, "symbol", symbol)
        parts.append(f[f["traded"]].drop(columns="traded"))
    out = pd.concat(parts).replace([np.inf, -np.inf], np.nan)
    return out.sort_values(["date", "symbol"]).reset_index(drop=True)
