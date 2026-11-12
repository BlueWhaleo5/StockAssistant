"""Bài 7.1: In các fold walk-forward thật của dự án (train 3 năm, test 6 tháng, trượt 6 tháng, đệm h+1 phiên).

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt07_walk_forward.py
"""
import _setup  # noqa: F401
import pandas as pd

from src.models.train import walk_forward_splits

H = 10                                          # số phiên giữ của nhãn → khoảng đệm H + 1 phiên
data = pd.read_parquet("data/processed/research.parquet", columns=["date"])
for i, (train_idx, test_idx) in enumerate(walk_forward_splits(data["date"], 3, 6, 6, gap=H + 1), 1):
    tr, te = data.loc[train_idx, "date"], data.loc[test_idx, "date"]
    gap_sessions = data.loc[(data["date"] > tr.max()) & (data["date"] < te.min()), "date"].nunique()
    print(f"Fold {i:>2}: train {tr.min():%Y-%m-%d} → {tr.max():%Y-%m-%d} | đệm {gap_sessions:>2} phiên | "
          f"test {te.min():%Y-%m-%d} → {te.max():%Y-%m-%d} | {len(train_idx):>7,} / {len(test_idx):>6,} dòng")
