"""R2: mô hình xếp hạng tương đối (kiểu Qlib/Numerai).

Nhãn = thứ hạng phần trăm trong ngày của lợi nhuận mở cửa t+1 → mở cửa t+1+h (giống CSRankNorm),
nên mô hình học "mã nào tốt hơn các mã khác cùng ngày", không học hướng của cả thị trường.
LightGBM hồi quy, walk-forward như Giai đoạn 3, trung bình nhiều seed để giảm phương sai.
"""
from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.models.train import EARLY_STOP, VALID_SHARE, walk_forward_splits
from src.utils.logging import get_logger

log = get_logger(__name__)
PARAMS = {"objective": "regression", "learning_rate": 0.03, "num_leaves": 31, "min_child_samples": 500,
          "subsample": 0.8, "subsample_freq": 1, "colsample_bytree": 0.8, "reg_lambda": 1.0,
          "n_jobs": 2, "n_estimators": 1000, "verbose": -1}


def rank_label(data: pd.DataFrame, ret: str) -> pd.Series:
    return data.groupby("date")[ret].rank(pct=True)


def train_latest(data: pd.DataFrame, features: list[str], label: str, train_years: int, gap: int,
                 seeds: list[int]) -> list[lgb.LGBMRegressor]:
    """Train trên train_years năm gần nhất có nhãn, giống một fold walk-forward; trả về một mô hình mỗi seed."""
    labelled = data.dropna(subset=[label])
    end = labelled["date"].max()
    train = labelled[labelled["date"] > end - pd.DateOffset(years=train_years)]
    sessions = np.sort(train["date"].unique())
    cut = int(len(sessions) * (1 - VALID_SHARE))
    fit = train[train["date"] < sessions[max(cut - gap, 1)]]
    valid = train[train["date"] >= sessions[cut]]
    models = []
    for seed in seeds:
        model = lgb.LGBMRegressor(**PARAMS, random_state=seed)
        model.fit(fit[features], fit[label], eval_X=(valid[features],), eval_y=(valid[label],),
                  callbacks=[lgb.early_stopping(EARLY_STOP, verbose=False)])
        models.append(model)
    return models


def predict(models: list[lgb.LGBMRegressor], X: pd.DataFrame) -> np.ndarray:
    return np.mean([m.predict(X) for m in models], axis=0)


def walk_forward_rank(data: pd.DataFrame, features: list[str], label: str, validation: dict, gap: int,
                      seeds: list[int]) -> tuple[pd.Series, dict]:
    """Điểm out-of-sample (trung bình các seed) cho mọi dòng trong giai đoạn test."""
    score = pd.Series(np.nan, index=data.index, name="score")
    importance = pd.Series(0.0, index=features)
    folds = []
    for train_idx, test_idx in walk_forward_splits(data["date"], validation["train_years"],
                                                   validation["test_months"], validation["step_months"], gap):
        train = data.loc[train_idx].dropna(subset=[label])
        sessions = np.sort(train["date"].unique())
        cut = int(len(sessions) * (1 - VALID_SHARE))
        fit = train[train["date"] < sessions[max(cut - gap, 1)]]
        valid = train[train["date"] >= sessions[cut]]
        preds, trees = [], []
        for seed in seeds:
            model = lgb.LGBMRegressor(**PARAMS, random_state=seed)
            model.fit(fit[features], fit[label], eval_X=(valid[features],), eval_y=(valid[label],),
                      callbacks=[lgb.early_stopping(EARLY_STOP, verbose=False)])
            preds.append(model.predict(data.loc[test_idx, features]))
            importance += pd.Series(model.booster_.feature_importance("gain"), index=features)
            trees.append(int(model.best_iteration_ or PARAMS["n_estimators"]))
        score.loc[test_idx] = np.mean(preds, axis=0)
        folds.append({"test_start": f"{data.loc[test_idx, 'date'].min():%Y-%m-%d}", "train_rows": int(len(fit)),
                      "trees": trees})
        log.info("Fold %s: %d dòng train, số cây %s", folds[-1]["test_start"], len(fit), trees)
    importance = importance / importance.sum()
    return score, {"folds": folds,
                   "importance": {k: float(v) for k, v in importance.sort_values(ascending=False).items()}}
