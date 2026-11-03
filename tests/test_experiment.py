"""Chống rò rỉ trong thí nghiệm: cột tương lai không được đè lên đặc trưng."""
import numpy as np
import pandas as pd

from src.backtest.screener import load_panel
from src.features.build import FEATURES, build_features
from src.models.experiment import prepare

SETTINGS = {
    "capital": {"amount": 1e12, "lot_size": 100, "allow_odd_lot": True},
    "universe": {"min_avg_value_20d": 0, "min_listed_sessions": 0, "exclude": []},
    "screener": {"value_spike_ratio": 3.0, "price_move": 0.04},
    "target": {"threshold": 0.02},
}


def test_prepare_keeps_features_untouched():
    rng = np.random.default_rng(1)
    n = 200
    close = 15 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    prices = pd.DataFrame({"date": pd.bdate_range("2024-01-01", periods=n), "open": close, "high": close * 1.01,
                           "low": close * 0.99, "close": close, "volume": rng.integers(1e5, 1e6, n)})
    feats = build_features({"AAA": prices}, prices, 5, 0.02)
    panel = load_panel({"AAA": prices}, pd.DatetimeIndex(prices["date"]))
    data = prepare(feats, panel, SETTINGS, [5, 20])
    merged = data.merge(feats, on=["date", "symbol"], suffixes=("", "_orig"))
    for col in FEATURES:
        pd.testing.assert_series_equal(merged[col], merged[f"{col}_orig"], check_names=False)
    # nhãn tương lai không được tính toán lại được từ đặc trưng ret_5 (quá khứ)
    both = data.dropna(subset=["fwd_ret_5"])
    assert abs(np.corrcoef(both["ret_5"], both["fwd_ret_5"])[0, 1]) < 0.5
