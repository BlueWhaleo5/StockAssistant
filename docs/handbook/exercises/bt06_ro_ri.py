"""Bài 6.3: Cài một rò rỉ dữ liệu có chủ đích, xem nó "đẹp" thế nào, rồi viết phép thử bắt được nó.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt06_ro_ri.py
"""
import _setup  # noqa: F401
import numpy as np
import pandas as pd

close = pd.read_parquet("data/raw/FPT.parquet").set_index("date")["close"]


def feature_ok(c: pd.Series) -> pd.Series:
    """Giá so với MA20 – chỉ dùng 20 phiên đã qua."""
    return c / c.rolling(20).mean() - 1


def feature_leaky(c: pd.Series) -> pd.Series:
    """Lỗi kinh điển: center=True lấy trung bình 10 phiên trước và 10 phiên SAU ngày t."""
    return c / c.rolling(20, center=True).mean() - 1


def leaks(fn, c: pd.Series, n_cuts: int = 8) -> bool:
    """Phép thử cắt dữ liệu: giá trị tại ngày t tính trên dữ liệu đến t phải bằng giá trị tính trên toàn bộ."""
    full = fn(c)
    for t in c.index[250::(len(c) - 250) // n_cuts]:
        if not np.isclose(fn(c[:t]).iloc[-1], full[t], equal_nan=True):
            return True
    return False


future = close.shift(-10) / close - 1          # lợi nhuận 10 phiên tới (chỉ để đo, không phải đặc trưng)
for fn in (feature_ok, feature_leaky):
    corr = fn(close).corr(future, method="spearman")
    print(f"{fn.__name__:<14} tương quan với lợi nhuận 10 phiên tới: {corr:+.3f} | phép thử báo rò rỉ: {leaks(fn, close)}")
