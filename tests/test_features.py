import numpy as np
import pandas as pd
import pytest

from src.features.build import FEATURES, add_indicators, add_label, add_relative_to_index, build_features, clean_ohlc


def _prices(n=150, seed=0):
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    open_ = close * (1 + rng.normal(0, 0.005, n))
    return pd.DataFrame({"date": pd.bdate_range("2024-01-01", periods=n), "open": open_,
                         "high": np.maximum(open_, close) * 1.01, "low": np.minimum(open_, close) * 0.99,
                         "close": close, "volume": rng.integers(1_000, 10_000, n)})


def test_no_lookahead():
    """Đặc trưng tính trên dữ liệu cắt tại ngày t phải bằng đặc trưng tính trên toàn bộ dữ liệu tại ngày t."""
    stock = _prices(seed=1).drop(index=30).reset_index(drop=True)   # mã thiếu một phiên như 2018-01-24
    index = _prices(seed=2)
    full = build_features({"FPT": stock}, index, horizon=5, threshold=0.02).set_index("date")
    checked = 0
    for t in stock["date"].iloc[50::7]:
        cut = build_features({"FPT": stock[stock["date"] <= t]}, index[index["date"] <= t],
                             horizon=5, threshold=0.02).set_index("date")
        assert t in cut.index, f"thiếu dòng {t:%Y-%m-%d} khi cắt dữ liệu"
        pd.testing.assert_series_equal(cut.loc[t, FEATURES], full.loc[t, FEATURES], check_names=False)
        checked += 1
    assert checked >= 10


def test_label_values_and_tail_nan():
    df = pd.DataFrame({"close": [100.0, 101.0, 103.0, 101.5, 99.0]})
    out = add_label(df, horizon=2, threshold=0.02)
    # 103/100 - 1 = 3% > 2%; 101.5/101 - 1 ≈ 0,5%; 99/103 - 1 < 0
    assert out["label"].iloc[:3].tolist() == [1.0, 0.0, 0.0]
    assert out["label"].iloc[3:].isna().all()


def test_clean_ohlc_widens_range():
    df = pd.DataFrame({"open": [15.34], "high": [15.83], "low": [15.58], "close": [15.83]})
    out = clean_ohlc(df)
    assert out.loc[0, "low"] == 15.34 and out.loc[0, "high"] == 15.83


def test_indicator_values():
    df = add_indicators(_prices())
    close = df["close"]
    assert df["ret_5"].iloc[30] == pytest.approx(close.iloc[30] / close.iloc[25] - 1)
    assert df["close_ma20"].iloc[30] == pytest.approx(close.iloc[30] / close.iloc[11:31].mean() - 1)
    assert df["rsi14"].dropna().between(0, 100).all()
    assert df["close_ma50"].iloc[:49].isna().all() and df["close_ma50"].iloc[49:].notna().all()


def test_rsi_and_macd_extremes():
    up = pd.DataFrame({"close": np.linspace(10, 20, 60), "volume": [1] * 60})
    down = pd.DataFrame({"close": np.linspace(20, 10, 60), "volume": [1] * 60})
    flat = pd.DataFrame({"close": [10.0] * 60, "volume": [1] * 60})
    assert (add_indicators(up)["rsi14"].dropna() == 100).all()
    assert (add_indicators(down)["rsi14"].dropna() == 0).all()
    assert (add_indicators(flat)["macd_hist"].dropna() == 0).all()


def test_zero_volume_rows_dropped():
    """Mã bị tạm ngừng giao dịch 20 phiên: volume_ratio20 = 0/0, dòng đó phải bị bỏ, không ra inf."""
    df = _prices(n=120)
    df.loc[60:85, "volume"] = 0
    out = build_features({"FPT": df}, _prices(n=120, seed=9), 5, 0.02)
    assert np.isfinite(out[FEATURES].to_numpy()).all()
    assert len(out) < 120 - 49


def test_relative_to_index_handles_missing_session():
    """Mã thiếu một phiên mà VN-Index có (như 2018-01-24) vẫn ghép đúng theo ngày."""
    index = _prices(seed=3)
    stock = add_indicators(_prices(seed=4).drop(index=10).reset_index(drop=True))
    out = add_relative_to_index(stock, index)
    index_ret_5 = index.set_index("date")["close"].pct_change(5)
    row = out.iloc[40]
    assert row["rel_ret_5"] == pytest.approx(row["ret_5"] - index_ret_5[row["date"]])


def test_build_features_long_format():
    out = build_features({"FPT": _prices(seed=5), "VCB": _prices(seed=6)}, _prices(seed=7), 5, 0.02)
    assert list(out.columns) == ["date", "symbol", *FEATURES, "label"]
    assert not out.duplicated(["date", "symbol"]).any()
    assert out[FEATURES].notna().all().all()
    assert out.groupby("symbol")["label"].apply(lambda s: s.tail(5).isna().all()).all()


def test_main_writes_parquet(tmp_path, monkeypatch):
    from src.features import build

    (tmp_path / "raw").mkdir()
    (tmp_path / "processed").mkdir()
    for i, sym in enumerate(["FPT", "VCB", "VNINDEX"]):
        _prices(seed=10 + i).to_parquet(tmp_path / "raw" / f"{sym}.parquet", index=False)
    settings = {"market": {"symbols": ["FPT", "VCB"], "index": "VNINDEX"},
                "target": {"horizon_days": 5, "threshold": 0.02}}
    monkeypatch.setattr(build, "get_settings", lambda: settings)
    monkeypatch.setattr(build, "get_path", lambda key: tmp_path / key)

    build.main()
    out = pd.read_parquet(tmp_path / "processed" / "features.parquet")
    assert set(out["symbol"]) == {"FPT", "VCB"}
    assert list(out.columns) == ["date", "symbol", *FEATURES, "label"]

    (tmp_path / "raw" / "VCB.parquet").unlink()
    with pytest.raises(SystemExit, match="VCB"):
        build.main()
