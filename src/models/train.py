"""Giai đoạn 3: huấn luyện LightGBM với walk-forward validation.

Mỗi fold: train trên cửa sổ trượt train_years năm, bỏ `gap` phiên cuối để nhãn của tập train
(nhìn tới open[t+1+horizon]) không chạm vào giai đoạn test; test trên test_months tháng kế tiếp;
trượt step_months tháng. Trong tập train, phần cuối VALID_SHARE số phiên (cách thêm `gap` phiên)
dùng để dừng sớm.

Thí nghiệm so sánh các cấu hình: python -m src.models.experiment
"""
from __future__ import annotations

from collections.abc import Iterator

import lightgbm as lgb
import numpy as np
import pandas as pd

PARAMS = {"objective": "binary", "learning_rate": 0.03, "num_leaves": 15, "min_child_samples": 200,
          "subsample": 0.8, "subsample_freq": 1, "colsample_bytree": 0.8, "reg_lambda": 1.0,
          "n_jobs": 2, "n_estimators": 500, "verbose": -1}
VALID_SHARE = 0.2
EARLY_STOP = 50
MIN_TRAIN_ROWS = 500


def walk_forward_splits(dates: pd.Series, train_years: int, test_months: int, step_months: int,
                        gap: int = 0) -> Iterator[tuple[pd.Index, pd.Index]]:
    """Sinh (train_idx, test_idx) là nhãn index của `dates`, theo thời gian, không xáo trộn."""
    sessions = pd.DatetimeIndex(dates.unique()).sort_values()
    test_start = sessions[0] + pd.DateOffset(years=train_years)
    while test_start <= sessions[-1]:
        test_end = test_start + pd.DateOffset(months=test_months)
        train_sessions = sessions[(sessions >= test_start - pd.DateOffset(years=train_years))
                                  & (sessions < test_start)]
        if gap:
            train_sessions = train_sessions[:-gap]
        train_idx = dates.index[dates.isin(train_sessions)]
        test_idx = dates.index[(dates >= test_start) & (dates < test_end)]
        if len(test_idx):
            yield train_idx, test_idx
        test_start += pd.DateOffset(months=step_months)


def fit_model(train: pd.DataFrame, features: list[str], label: str, gap: int,
              random_state: int = 42) -> lgb.LGBMClassifier:
    """Train một mô hình; phần cuối tập train (theo thời gian) dùng để dừng sớm."""
    sessions = np.sort(train["date"].unique())
    cut = int(len(sessions) * (1 - VALID_SHARE))
    fit = train[train["date"] < sessions[max(cut - gap, 1)]]
    valid = train[train["date"] >= sessions[cut]]
    model = lgb.LGBMClassifier(**PARAMS, random_state=random_state)
    model.fit(fit[features], fit[label], eval_X=(valid[features],), eval_y=(valid[label],),
              callbacks=[lgb.early_stopping(EARLY_STOP, verbose=False)])
    return model


def walk_forward_predict(data: pd.DataFrame, features: list[str], label: str, train_mask: pd.Series,
                         validation: dict, gap: int, random_state: int = 42) -> tuple[pd.Series, dict]:
    """Dự đoán out-of-sample cho mọi dòng nằm trong các giai đoạn test.

    train_mask chọn dòng được dùng để train (ví dụ chỉ ứng viên của bộ lọc); mọi dòng trong giai đoạn
    test đều được dự đoán, để có thể chọn mua trong một tập khác tập train.
    Trả về (xác suất theo index của data, thông tin: số fold, feature importance trung bình).
    """
    probs = pd.Series(np.nan, index=data.index, name="prob")
    importance = pd.Series(0.0, index=features)
    folds = []
    for train_idx, test_idx in walk_forward_splits(data["date"], validation["train_years"],
                                                   validation["test_months"], validation["step_months"], gap):
        train = data.loc[train_idx]
        train = train[train_mask.loc[train_idx] & train[label].notna()]
        if len(train) < MIN_TRAIN_ROWS or train[label].nunique() < 2:
            continue
        model = fit_model(train, features, label, gap, random_state)
        test = data.loc[test_idx]
        probs.loc[test_idx] = model.predict_proba(test[features])[:, 1]
        importance += pd.Series(model.booster_.feature_importance("gain"), index=features)
        folds.append({"test_start": f"{test['date'].min():%Y-%m-%d}", "train_rows": int(len(train)),
                      "trees": int(model.best_iteration_ or PARAMS["n_estimators"])})
    importance = (importance / importance.sum()).sort_values(ascending=False) if folds else importance
    return probs, {"folds": folds, "importance": {k: float(v) for k, v in importance.items()}}


if __name__ == "__main__":
    raise SystemExit("Chưa có mô hình chính thức. Chạy thí nghiệm: python -m src.models.experiment")
