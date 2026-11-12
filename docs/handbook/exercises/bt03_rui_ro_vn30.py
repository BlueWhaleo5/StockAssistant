"""Bài 3.4: Lợi nhuận, rủi ro và sụt giảm của VN30 từ 2018 đến nay.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt03_rui_ro_vn30.py
"""
import _setup  # noqa: F401
from math import erf, sqrt

import numpy as np
import pandas as pd

close = pd.read_parquet("data/raw/VN30.parquet").set_index("date")["close"]
ret = close.pct_change().dropna()
years = (close.index[-1] - close.index[0]).days / 365.25

total = close.iloc[-1] / close.iloc[0] - 1
cagr = (1 + total) ** (1 / years) - 1
vol = ret.std() * np.sqrt(250)
sharpe = ret.mean() / ret.std() * np.sqrt(250)

drawdown = close / close.cummax() - 1
trough = drawdown.idxmin()
peak = close[:trough].idxmax()

print(f"Giai đoạn {close.index[0]:%Y-%m-%d} → {close.index[-1]:%Y-%m-%d} ({years:.1f} năm)")
print(f"Tổng lợi nhuận {total:.1%}, CAGR {cagr:.1%}")
print(f"Độ biến động năm hoá {vol:.1%}, Sharpe (lãi suất phi rủi ro = 0) {sharpe:.2f}")
print(f"MaxDD {drawdown.min():.1%}: đỉnh {peak:%Y-%m-%d} → đáy {trough:%Y-%m-%d}")

# Đuôi dày: số phiên lệch quá 4 độ lệch chuẩn, so với kỳ vọng nếu lợi nhuận có phân phối chuẩn.
z = (ret - ret.mean()) / ret.std()
p4 = 1 - erf(4 / sqrt(2))                       # P(|Z| > 4) của phân phối chuẩn ≈ 0,0063%
print(f"Phiên |z| > 4: thực tế {int((z.abs() > 4).sum())}, nếu phân phối chuẩn chỉ kỳ vọng {p4 * len(z):.2f}")
print(f"Độ nhọn dư (excess kurtosis) {ret.kurt():.1f}; phân phối chuẩn = 0")

# Lợi nhuận log cộng được, lợi nhuận đơn thì không.
log_sum = np.log1p(ret).sum()
print(f"Tổng log-return {log_sum:.4f} → exp − 1 = {np.expm1(log_sum):.1%} (khớp tổng lợi nhuận ở trên)")
