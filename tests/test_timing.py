import numpy as np
import pandas as pd
import pytest

from src.features.build import build_features
from src.models.timing import MARKET_FEATURES, add_label, market_features, rule_signals, walk_forward_probs


def _prices(n=320, seed=0, start="2022-01-03"):
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0.0005, 0.015, n)))
    open_ = close * (1 + rng.normal(0, 0.003, n))
    return pd.DataFrame({"date": pd.bdate_range(start, periods=n), "open": open_,
                         "high": np.maximum(open_, close) * 1.01, "low": np.minimum(open_, close) * 0.99,
                         "close": close, "volume": rng.integers(10_000, 100_000, n)})


def test_market_features_no_lookahead():
    index = _prices(seed=1)
    stocks = {f"S{i}": _prices(seed=10 + i) for i in range(4)}
    feats = build_features(stocks, index, 5, 0.02)
    full = market_features(feats, index)
    for t in full.index[::25]:
        cut_feats = build_features({k: v[v["date"] <= t] for k, v in stocks.items()}, index[index["date"] <= t], 5, 0.02)
        cut = market_features(cut_feats, index[index["date"] <= t])
        pd.testing.assert_series_equal(cut.loc[t, MARKET_FEATURES], full.loc[t, MARKET_FEATURES], check_names=False)


def test_label_uses_next_opens():
    target = pd.DataFrame({"date": pd.bdate_range("2024-01-01", periods=5),
                           "open": [10.0, 10.0, 11.0, 9.0, 12.0], "close": [99.0] * 5})
    market = pd.DataFrame(index=target["date"])
    label = add_label(market, target, horizon=2)
    # ngày 0: open[1]=10 → open[3]=9: giảm; ngày 1: open[2]=11 → open[4]=12: tăng
    assert label.iloc[:2].tolist() == [0.0, 1.0]
    assert label.iloc[2:].isna().all()


def test_rules_and_walk_forward_only_out_of_sample():
    target = _prices(n=900, seed=3, start="2019-01-01")
    rng = np.random.default_rng(0)
    market = pd.DataFrame(rng.normal(size=(900, len(MARKET_FEATURES))), columns=MARKET_FEATURES,
                          index=target["date"])
    market["breadth_ma20"] = rng.random(900)
    rules = rule_signals(target, market)
    assert set(rules["Giá > MA200"].iloc[:199].unique()) == {0}         # chưa đủ 200 phiên thì đứng ngoài
    label = add_label(market, target, 20)
    probs = walk_forward_probs(market, label, {"train_years": 2, "test_months": 6, "step_months": 6}, 21, 0.1)
    assert probs.index.min() >= target["date"].min() + pd.DateOffset(years=2)
    assert probs.between(0, 1).all() and len(probs) > 100
