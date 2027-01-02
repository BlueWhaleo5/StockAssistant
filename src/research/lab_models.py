"""Walk-forward model comparison and cost-aware target allocation."""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.covariance import LedoitWolf
from sklearn.linear_model import Ridge

from src.features.build import FEATURES
from src.models.train import walk_forward_splits
from src.research.factors import FACTOR_NAMES
from src.research.lab_data import SLOW


def tree_parameters(seed: int) -> dict:
    return dict(
        n_estimators=60,
        num_leaves=15,
        min_child_samples=60,
        learning_rate=0.04,
        colsample_bytree=0.8,
        reg_lambda=2,
        n_jobs=2,
        random_state=seed,
        verbosity=-1,
    )


def design(d: pd.DataFrame, h: int) -> tuple:
    ret = f"ret_fwd_{h}"
    columns = FEATURES + FACTOR_NAMES + [c for c in ("fnet_20", "order_imb_5") if c in d]
    slow = h >= 20 and set(SLOW).issubset(d.columns) and d[SLOW].notna().any().any()
    if slow:
        columns = columns + SLOW
    x = d.groupby("date")[columns].rank(pct=True).fillna(0.5) - 0.5
    # Market-wide variables are constant across symbols; keep their natural scale.
    for key in ["breadth_ma20", "index_close_ma50"]:
        x[key] = d[key].fillna(0.0)
    y = d.groupby("date")[ret].rank(pct=True)
    return x, y, slow


def forecast(frame: pd.DataFrame, h: int, years: int, seeds: list[int], k: int, *, splits=None) -> tuple:
    d = frame.sort_values(["date", "symbol"]).reset_index(drop=True)
    ret = f"ret_fwd_{h}"
    x, y, slow = design(d, h)
    if splits is None:
        splits = walk_forward_splits(d.date, years, 6, 6, gap=h + 1)
    predictions = []
    folds = []
    for train, test in splits:
        fit = train[y.loc[train].notna()]
        if len(fit) < 100 or len(test) == 0:
            continue
        result = d.loc[test, ["date", "symbol", ret]].copy()
        result["ridge"] = Ridge(alpha=100).fit(x.loc[fit], y.loc[fit]).predict(x.loc[test])
        groups = d.loc[fit].groupby("date", sort=False).size().to_numpy()
        grades = np.ceil(y.loc[fit] * 5).astype(int) - 1
        trees, rankers = [], []
        for seed in seeds:
            params = tree_parameters(seed)
            tree = lgb.LGBMRegressor(**params).fit(x.loc[fit], y.loc[fit])
            trees.append(tree.predict(x.loc[test]))
            ranker = lgb.LGBMRanker(**params, objective="lambdarank", lambdarank_truncation_level=k + 3)
            ranker.fit(x.loc[fit], grades, group=groups, eval_at=[k])
            rankers.append(ranker.predict(x.loc[test]))
        result["lightgbm"] = np.mean(trees, axis=0)
        result["lambdarank"] = np.mean(rankers, axis=0)
        names = ["ridge", "lightgbm", "lambdarank"]
        if slow:
            result["fundamental"] = Ridge(alpha=100).fit(x.loc[fit, SLOW], y.loc[fit]).predict(x.loc[test, SLOW])
        result["ensemble"] = result.groupby("date")[names].rank(pct=True).mean(axis=1)
        folds.append(
            dict(
                train_end=str(d.date.loc[fit].max().date()),
                test_start=str(result.date.min().date()),
                test_end=str(result.date.max().date()),
                train_rows=len(fit),
                gap=h + 1,
            )
        )
        predictions.append(result)
    if not predictions:
        raise ValueError("Không đủ dữ liệu cho walk-forward")
    return pd.concat(predictions, ignore_index=True), folds


def allocate(history: pd.DataFrame, mu: np.ndarray, old: np.ndarray, h: int, cost: float) -> np.ndarray:
    """Long-only continuous targets, with cash, shrunk covariance and turnover penalty."""
    cov = LedoitWolf().fit(history.fillna(0).to_numpy()).covariance_ * h

    def loss(w):
        return 3 * w @ cov @ w - w @ mu + cost * np.sum(np.abs(w - old))

    cap = min(1.0, 2 / len(old))
    result = minimize(
        loss,
        np.zeros(len(old)),
        method="SLSQP",
        bounds=[(0.0, cap)] * len(old),
        constraints=[{"type": "ineq", "fun": lambda w: 1 - w.sum()}],
        tol=1e-8,
    )
    if not result.success or not np.isfinite(result.x).all() or result.x.sum() > 1.000001:
        raise RuntimeError(f"Không tìm được tỷ trọng hợp lệ: {result.message}")
    return np.clip(result.x, 0, cap)
