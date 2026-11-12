"""Bài 8.2: Chất lượng điểm out-of-sample của mô hình model_10, so với từng yếu tố đơn.

Dùng file data/processed/research_model.parquet do `python -m src.research.run model` tạo ra.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt08_chat_luong_mo_hinh.py
"""
import _setup  # noqa: F401
import numpy as np
import pandas as pd

from src.research.analysis import daily_rank_ic, quantile_excess

IS_END = pd.Timestamp("2021-03-22")
data = pd.read_parquet("data/processed/research.parquet")
scores = pd.read_parquet("data/processed/research_model.parquet")
d = data.merge(scores, on=["date", "symbol"])
d = d[d["date"] >= IS_END]

print("Ngoài mẫu, giữ 10 phiên (t tính trên mẫu không chồng lấn):")
for col in ["model_10", "low_vol", "mom_12_1", "low_price", "rev_1w"]:
    ic = daily_rank_ic(d, col, "fwd_ret_10")
    every = ic.iloc[::10]
    t = every.mean() / every.std() * np.sqrt(len(every))
    print(f"  {col:<10} RankIC {ic.mean():+.3f} | t {t:+.1f} | IC > 0: {(ic > 0).mean():.0%}")

ic = daily_rank_ic(d, "model_10", "fwd_ret_10")
print("model_10 theo năm: " + ", ".join(f"{y}: {v:+.3f}" for y, v in ic.groupby(ic.index.year).mean().items()))
q = quantile_excess(d, "model_10", "fwd_ret_10").mean() * 100
print("model_10, lợi nhuận vượt trội theo nhóm: " + ", ".join(f"{int(k)}: {v:+.2f}%" for k, v in q.items()))
