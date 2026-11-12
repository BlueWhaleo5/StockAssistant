"""Bài 8.3: Tự train LightGBM xếp hạng trên vài fold walk-forward; so RankIC khi bỏ bớt đặc trưng.

Câu hỏi: hai đặc trưng toàn thị trường (index_close_ma50, breadth_ma20) có cùng giá trị cho mọi mã trong
một ngày. Chúng có giúp được việc xếp hạng các mã TRONG ngày không? Chạy dưới 1 phút.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt08b_train_mot_fold.py
"""
import _setup  # noqa: F401
import lightgbm as lgb
import numpy as np
import pandas as pd

from src.features.build import FEATURES
from src.models.train import walk_forward_splits
from src.research.analysis import daily_rank_ic
from src.research.factors import FACTOR_NAMES
from src.research.model import EARLY_STOP, PARAMS, VALID_SHARE, rank_label

H = 10
MARKET = ["index_close_ma50", "breadth_ma20"]
ALL = FEATURES + FACTOR_NAMES
SETS = {"đủ 39 đầu vào": ALL, "bỏ 2 đặc trưng thị trường": [c for c in ALL if c not in MARKET]}

data = pd.read_parquet("data/processed/research.parquet")
data["label"] = rank_label(data, f"fwd_ret_{H}")
folds = list(walk_forward_splits(data["date"], 3, 6, 6, gap=H + 1))[:-1]   # bỏ fold cuối (chưa đủ nhãn)


def fit_predict(train: pd.DataFrame, test: pd.DataFrame, cols: list[str]) -> tuple[np.ndarray, int]:
    train = train.dropna(subset=["label"])
    sessions = np.sort(train["date"].unique())
    cut = int(len(sessions) * (1 - VALID_SHARE))            # 20% cuối của tập train để dừng sớm
    fit = train[train["date"] < sessions[cut - (H + 1)]]
    valid = train[train["date"] >= sessions[cut]]
    model = lgb.LGBMRegressor(**PARAMS, random_state=1)
    model.fit(fit[cols], fit["label"], eval_X=(valid[cols],), eval_y=(valid["label"],),
              callbacks=[lgb.early_stopping(EARLY_STOP, verbose=False)])
    return model.predict(test[cols]), model.best_iteration_


rows = []
for i, (train_idx, test_idx) in enumerate(folds, 1):
    test = data.loc[test_idx, ["date", "symbol", f"fwd_ret_{H}"]].copy()
    for name, cols in SETS.items():
        test["score"], trees = fit_predict(data.loc[train_idx], data.loc[test_idx], cols)
        ic = daily_rank_ic(test, "score", f"fwd_ret_{H}")
        rows.append({"fold": i, "test_start": f"{test['date'].min():%Y-%m}", "set": name,
                     "rank_ic": ic.mean(), "trees": trees})
    print(f"Fold {i:>2} xong", flush=True)

table = pd.DataFrame(rows).pivot_table(index=["fold", "test_start"], columns="set", values="rank_ic")
print(table.round(3).to_string())
print("\nTrung bình các fold:")
print(table.mean().round(4).to_string())
trees = pd.DataFrame(rows).groupby("set")["trees"].median()
print("\nSố cây trung vị sau dừng sớm:", trees.to_dict())
