"""Giai đoạn 3: huấn luyện LightGBM với walk-forward validation.

Chạy: python -m src.models.train
Đầu ra: models/<version>.pkl và reports/<version>_metrics.json
"""
from __future__ import annotations

from collections.abc import Iterator

import pandas as pd


def walk_forward_splits(dates: pd.Series, train_years: int, test_months: int,
                        step_months: int) -> Iterator[tuple[pd.Index, pd.Index]]:
    """Sinh cặp (train_idx, test_idx) theo thời gian, không xáo trộn. TODO."""
    raise NotImplementedError


def train(features: pd.DataFrame):
    """Train qua các fold, trả về mô hình cuối và dự đoán out-of-sample. TODO."""
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit("TODO")
