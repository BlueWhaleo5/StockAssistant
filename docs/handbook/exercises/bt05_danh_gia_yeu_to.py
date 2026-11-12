"""Bài 5.1–5.2: Đánh giá một yếu tố theo kiểu Alphalens.

RankIC theo ngày, t-stat đúng cách (mẫu không chồng lấn), RankIC theo năm, lợi nhuận vượt trội của 5 nhóm.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt05_danh_gia_yeu_to.py [yếu_tố] [số_phiên_giữ]
Ví dụ: ... bt05_danh_gia_yeu_to.py mom_12_1 20
"""
import _setup  # noqa: F401
import sys

import numpy as np
import pandas as pd

from src.research.analysis import daily_rank_ic, quantile_excess

FACTOR = sys.argv[1] if len(sys.argv) > 1 else "low_vol"
H = int(sys.argv[2]) if len(sys.argv) > 2 else 20
IS_END = pd.Timestamp("2021-03-22")             # hết giai đoạn trong mẫu

data = pd.read_parquet("data/processed/research.parquet")
ret = f"fwd_ret_{H}"
ic = daily_rank_ic(data, FACTOR, ret)


def t_stat(x: pd.Series) -> float:
    return float(x.mean() / x.std() * np.sqrt(len(x)))


print(f"Yếu tố {FACTOR}, giữ {H} phiên")
for name, part in [("Trong mẫu", ic[ic.index < IS_END]), ("Ngoài mẫu", ic[ic.index >= IS_END])]:
    every_h = part.iloc[::H]                    # lợi nhuận H phiên chồng lấn nhau: chỉ lấy 1 ngày mỗi H phiên
    print(f"  {name}: IC TB {part.mean():+.3f} | IC > 0: {(part > 0).mean():.0%} | "
          f"t ngây thơ {t_stat(part):+.1f} | t không chồng lấn {t_stat(every_h):+.1f} ({len(every_h)} mẫu)")

by_year = ic.groupby(ic.index.year).mean()
print("  RankIC theo năm: " + ", ".join(f"{y}: {v:+.3f}" for y, v in by_year.items()))

q = quantile_excess(data[data["date"] >= IS_END], FACTOR, ret).mean() * 100
print("  Ngoài mẫu, lợi nhuận vượt trội TB mỗi kỳ theo nhóm (1 = thấp nhất, 5 = cao nhất): "
      + ", ".join(f"{int(k)}: {v:+.2f}%" for k, v in q.items()))
