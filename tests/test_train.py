import numpy as np
import pandas as pd

from src.models.train import walk_forward_predict, walk_forward_splits

VALIDATION = {"train_years": 1, "test_months": 3, "step_months": 3}


def _dates(start="2020-01-01", periods=600, symbols=2):
    d = pd.bdate_range(start, periods=periods)
    return pd.Series(np.repeat(d, symbols))


def test_splits_are_ordered_non_overlapping_with_gap():
    dates = _dates()
    splits = list(walk_forward_splits(dates, 1, 3, 3, gap=6))
    assert len(splits) >= 5
    sessions = pd.DatetimeIndex(dates.unique())
    for train_idx, test_idx in splits:
        train_end, test_start = dates[train_idx].max(), dates[test_idx].min()
        between = sessions[(sessions > train_end) & (sessions < test_start)]
        assert len(between) == 6                                     # đúng gap phiên bị bỏ
        assert dates[train_idx].min() >= test_start - pd.DateOffset(years=1, days=7)   # cửa sổ trượt 1 năm
    tests = [dates[t] for _, t in splits]
    for a, b in zip(tests, tests[1:]):
        assert a.max() < b.min()                                     # các giai đoạn test nối tiếp, không chồng


def test_walk_forward_predict_learns_signal_and_respects_mask():
    rng = np.random.default_rng(0)
    dates = _dates(periods=700, symbols=20)
    n = len(dates)
    x = rng.normal(size=n)
    data = pd.DataFrame({"date": dates, "symbol": np.tile([f"S{i}" for i in range(20)], 700),
                         "x": x, "noise": rng.normal(size=n)})
    data["label"] = (x + rng.normal(scale=0.5, size=n) > 0).astype(float)
    mask = pd.Series(True, index=data.index)
    probs, info = walk_forward_predict(data, ["x", "noise"], "label", mask, VALIDATION, gap=6)
    first_test = pd.Timestamp(info["folds"][0]["test_start"])
    assert probs[data["date"] < first_test].isna().all()             # không dự đoán trong năm train đầu
    oos = probs.notna()
    assert np.corrcoef(probs[oos], data.loc[oos, "x"])[0, 1] > 0.8
    assert list(info["importance"])[0] == "x"

    only_half = pd.Series(data["symbol"].isin([f"S{i}" for i in range(10)]), index=data.index)
    _, info_half = walk_forward_predict(data, ["x", "noise"], "label", only_half, VALIDATION, gap=6)
    assert info_half["folds"][0]["train_rows"] < info["folds"][0]["train_rows"]
