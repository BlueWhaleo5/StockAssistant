import numpy as np
import pandas as pd
import pytest

from src.features import build
from src.features.build import (FEATURES, INFO, LISTED_CAP, add_breadth, add_indicators, add_label,
                                add_listed_sessions, add_relative_to_index, build_features, clean_ohlc,
                                fill_sessions)

COLUMNS = ["date", "symbol", *INFO, *FEATURES, "label"]


def _prices(n=150, seed=0, start="2024-01-01"):
    rng = np.random.default_rng(seed)
    close = 50 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    open_ = close * (1 + rng.normal(0, 0.005, n))
    return pd.DataFrame({"date": pd.bdate_range(start, periods=n), "open": open_,
                         "high": np.maximum(open_, close) * 1.01, "low": np.minimum(open_, close) * 0.99,
                         "close": close, "volume": rng.integers(1_000, 10_000, n)})


def _flat(closes, volumes=None):
    closes = np.asarray(closes, dtype=float)
    n = len(closes)
    return pd.DataFrame({"date": pd.bdate_range("2024-01-01", periods=n), "open": closes, "high": closes,
                         "low": closes, "close": closes,
                         "volume": volumes if volumes is not None else [1000] * n})


def test_no_lookahead():
    """Đặc trưng tính trên dữ liệu cắt tại ngày t phải bằng đặc trưng tính trên toàn bộ dữ liệu tại ngày t.

    Hai mã để kiểm cả đặc trưng liên mã (breadth_ma20); một mã thiếu phiên để kiểm fill_sessions;
    một mã niêm yết muộn để kiểm listed_sessions.
    """
    stock = _prices(n=300, seed=1).drop(index=[30, 120, 121]).reset_index(drop=True)
    late = _prices(n=220, seed=3, start="2024-05-06")
    index = _prices(n=300, seed=2)
    prices = {"FPT": stock, "NEW": late}
    full = build_features(prices, index, horizon=5, threshold=0.02).set_index(["date", "symbol"])
    checked = 0
    for t in stock["date"].iloc[60::9]:
        cut_prices = {k: v[v["date"] <= t] for k, v in prices.items()}
        cut = build_features(cut_prices, index[index["date"] <= t], horizon=5,
                             threshold=0.02).set_index(["date", "symbol"])
        for sym in ["FPT", "NEW"]:
            if (t, sym) not in full.index:
                continue
            assert (t, sym) in cut.index, f"thiếu dòng {sym} {t:%Y-%m-%d} khi cắt dữ liệu"
            pd.testing.assert_series_equal(cut.loc[(t, sym), FEATURES], full.loc[(t, sym), FEATURES],
                                           check_names=False)
            checked += 1
    assert checked >= 30


def test_label_uses_next_open_and_tail_nan():
    df = pd.DataFrame({"open": [50.0, 100.0, 101.0, 103.0, 101.5, 99.0],
                       "close": [200.0, 1.0, 1.0, 1.0, 1.0, 1.0]})       # close không được dùng
    out = add_label(df, horizon=2, threshold=0.02)
    # ngày 0: mua mở cửa ngày 1 (100), bán mở cửa ngày 3 (103) → 3% > 2%
    # ngày 1: 101 → 101.5 ≈ 0,5%; ngày 2: 103 → 99 < 0
    assert out["label"].iloc[:3].tolist() == [1.0, 0.0, 0.0]
    assert out["label"].iloc[3:].isna().all()


def test_clean_ohlc_widens_range():
    df = pd.DataFrame({"open": [15.34], "high": [15.83], "low": [15.58], "close": [15.83]})
    out = clean_ohlc(df)
    assert out.loc[0, "low"] == 15.34 and out.loc[0, "high"] == 15.83


def test_fill_sessions_marks_untraded():
    df = _flat([10.0, 11.0, 12.0, 13.0]).drop(index=1)              # mã không có dòng ngày thứ hai
    df.loc[3, "volume"] = 0                                         # dòng có nhưng khối lượng 0
    cal = pd.DatetimeIndex(pd.bdate_range("2023-12-28", periods=10))
    out = fill_sessions(df, cal)
    assert list(out["date"]) == list(pd.bdate_range("2024-01-01", periods=4))   # chỉ từ phiên đầu đến phiên cuối của mã
    assert list(out["traded"]) == [True, False, True, False]
    filled = out.iloc[1]
    assert filled["close"] == 10.0 and filled["open"] == 10.0 and filled["volume"] == 0


def test_filled_sessions_not_in_output_and_shrink_liquidity():
    """Mã chỉ giao dịch cách phiên: thanh khoản trung bình phải bằng một nửa so với khi tính trên dòng có."""
    index = _prices(n=120, seed=9)
    stock = _prices(n=120, seed=4).iloc[::2].reset_index(drop=True)
    stock["volume"] = 1000
    out = build_features({"ABC": stock}, index, 5, 0.02)
    assert set(out["date"]) <= set(stock["date"])
    row = out.iloc[-1]
    traded_closes = stock.set_index("date")["close"].loc[:row["date"]].tail(10)   # 10 phiên có giao dịch trong 20 phiên
    assert row["avg_value20"] == pytest.approx(traded_closes.sum() * 1000 * 1000 / 20)


def test_indicator_values():
    df = add_indicators(_prices())
    close = df["close"]
    assert df["ret_5"].iloc[30] == pytest.approx(close.iloc[30] / close.iloc[25] - 1)
    assert df["close_ma20"].iloc[30] == pytest.approx(close.iloc[30] / close.iloc[11:31].mean() - 1)
    assert df["rsi14"].dropna().between(0, 100).all()
    assert df["close_ma50"].iloc[:49].isna().all() and df["close_ma50"].iloc[49:].notna().all()


def test_rsi_and_macd_extremes():
    assert (add_indicators(_flat(np.linspace(10, 20, 60)))["rsi14"].dropna() == 100).all()
    assert (add_indicators(_flat(np.linspace(20, 10, 60)))["rsi14"].dropna() == 0).all()
    assert (add_indicators(_flat([10.0] * 60))["macd_hist"].dropna() == 0).all()


def test_value_ratio_uses_previous_sessions():
    volumes = [1000] * 25 + [4000]
    df = add_indicators(_flat([10.0] * 26, volumes))
    assert df["value_ratio20"].iloc[-1] == pytest.approx(4.0)       # 4000 so với TB 20 phiên trước = 1000
    assert df["value_ratio20"].iloc[-2] == pytest.approx(1.0)
    assert df["avg_value20"].iloc[-1] == pytest.approx(10 * 1000 * (19 * 1000 + 4000) / 20)


def test_breakout_compares_previous_highs():
    closes = [10.0] * 25 + [10.5]
    df = add_indicators(_flat(closes))
    assert df["breakout20"].iloc[-1] == pytest.approx(0.05)
    assert df["breakout20"].iloc[-2] == pytest.approx(0.0)


def test_limit_streaks():
    closes = [10.0, 10.69, 11.43, 12.23, 12.0, 11.16, 10.38]        # +6,9% x3, giảm nhẹ, −7% x2
    df = add_indicators(_flat(closes))
    assert df["limit_up_streak"].tolist() == [0, 1, 2, 3, 0, 0, 0]
    assert df["limit_down_streak"].tolist() == [0, 0, 0, 0, 0, 1, 2]

    not_closing_high = _flat([10.0, 10.7])
    not_closing_high.loc[1, "high"] = 10.8                          # tăng 7% nhưng không đóng ở giá cao nhất
    assert add_indicators(not_closing_high)["limit_up_streak"].iloc[-1] == 0


def test_gap():
    df = _flat([10.0, 10.0])
    df.loc[1, "open"] = 10.3
    assert add_indicators(df)["gap"].iloc[-1] == pytest.approx(0.03)


def test_listed_sessions():
    start = pd.Timestamp("2024-01-01")
    seasoned = add_listed_sessions(_flat([10.0] * 5), data_start=start)
    assert (seasoned["listed_sessions"] == LISTED_CAP).all()
    young = add_listed_sessions(_flat([10.0] * 5), data_start=start - pd.Timedelta(days=60))
    assert young["listed_sessions"].tolist() == [1, 2, 3, 4, 5]


def test_breadth_counts_traded_stocks_per_day():
    d = pd.to_datetime(["2024-01-01", "2024-01-02"])
    a = pd.DataFrame({"date": d, "traded": [True, True], "close_ma20": [0.1, -0.1]})
    b = pd.DataFrame({"date": d, "traded": [True, False], "close_ma20": [0.2, 0.3]})
    out_a, out_b = add_breadth([a, b])
    assert out_a["breadth_ma20"].tolist() == [1.0, 0.0]             # ngày 2: chỉ a có giao dịch, a dưới MA20
    assert out_b["breadth_ma20"].tolist() == [1.0, 0.0]


def test_zero_volume_rows_dropped():
    """Mã bị tạm ngừng giao dịch 26 phiên: không xuất dòng nào trong thời gian đó, không ra inf."""
    df = _prices(n=120)
    df.loc[60:85, "volume"] = 0
    out = build_features({"FPT": df}, _prices(n=120, seed=9), 5, 0.02)
    assert np.isfinite(out[FEATURES].to_numpy()).all()
    assert not out["date"].isin(df.loc[60:85, "date"]).any()


def test_relative_to_index_handles_missing_session():
    """Mã thiếu một phiên mà VN-Index có (như 2018-01-24) vẫn ghép đúng theo ngày."""
    index = _prices(seed=3)
    stock = add_indicators(_prices(seed=4).drop(index=10).reset_index(drop=True))
    out = add_relative_to_index(stock, index)
    index_ret_5 = index.set_index("date")["close"].pct_change(5)
    row = out.iloc[60]
    assert row["rel_ret_5"] == pytest.approx(row["ret_5"] - index_ret_5[row["date"]])
    index_close = index.set_index("date")["close"]
    expected = index_close[row["date"]] / index_close.loc[:row["date"]].tail(50).mean() - 1
    assert row["index_close_ma50"] == pytest.approx(expected)


def test_build_features_long_format():
    out = build_features({"FPT": _prices(seed=5), "VCB": _prices(seed=6)}, _prices(seed=7), 5, 0.02)
    assert list(out.columns) == COLUMNS
    assert not out.duplicated(["date", "symbol"]).any()
    assert out[FEATURES].notna().all().all()
    assert out["breadth_ma20"].isin([0.0, 0.5, 1.0]).all()
    assert out.groupby("symbol")["label"].apply(lambda s: s.tail(6).isna().all()).all()


def test_main_writes_parquet(tmp_path, monkeypatch):
    (tmp_path / "raw").mkdir()
    (tmp_path / "processed").mkdir()
    for i, sym in enumerate(["FPT", "VCB", "ABC", "VNINDEX"]):
        _prices(seed=10 + i).to_parquet(tmp_path / "raw" / f"{sym}.parquet", index=False)
    settings = {"market": {"symbols": ["FPT", "VCB"], "index": "VNINDEX"},
                "target": {"horizon_days": 5, "threshold": 0.02}}
    monkeypatch.setattr(build, "get_settings", lambda: settings)
    monkeypatch.setattr(build, "get_path", lambda key: tmp_path / key)
    monkeypatch.setattr(build, "load_universe",
                        lambda: pd.DataFrame({"symbol": ["ABC", "FPT", "XYZ"]}))   # XYZ chưa có dữ liệu

    build.main()
    out = pd.read_parquet(tmp_path / "processed" / "features.parquet")
    assert set(out["symbol"]) == {"FPT", "VCB", "ABC"}                # XYZ bị bỏ qua, không dừng
    assert list(out.columns) == COLUMNS

    (tmp_path / "raw" / "VCB.parquet").unlink()                       # mã đối chứng thiếu thì dừng
    with pytest.raises(SystemExit, match="VCB"):
        build.main()
