import numpy as np
import pandas as pd
import pytest

from src.features.build import build_features
from src.screener.scan import explain, new_listings, scan, scan_frame

SETTINGS = {
    "capital": {"amount": 2_000_000, "lot_size": 100, "allow_odd_lot": False},
    "universe": {"min_avg_value_20d": 1e9, "min_listed_sessions": 60,
                 "exclude_status": ["warning", "control", "unknown"], "watch_status": ["special_limit"],
                 "exclude": ["BAD"]},
    "screener": {"value_spike_ratio": 3.0, "price_move": 0.04, "top_n": 3},
}
DAY = pd.Timestamp("2026-11-02")


def _row(symbol, date=DAY, **kw):
    base = {"date": date, "symbol": symbol, "close": 15.0, "ret_1": 0.01, "value_ratio20": 1.0,
            "breakout20": -0.05, "breakout250": -0.2, "limit_up_streak": 0, "limit_down_streak": 0,
            "avg_value20": 5e9, "listed_sessions": 250}
    return {**base, **kw}


def _frame(*rows):
    return pd.DataFrame(list(rows))


def _groups(out):
    return dict(zip(out["symbol"], out["group"]))


SPIKE = {"value_ratio20": 4.0, "ret_1": 0.05}


def test_spike_and_safe_is_buy_ranked_by_value_ratio():
    out = scan_frame(_frame(_row("AAA", **SPIKE), _row("BBB", value_ratio20=6.0, ret_1=0.06),
                            _row("CCC")), SETTINGS)
    assert _groups(out) == {"AAA": "buy", "BBB": "buy"}                   # CCC không có cờ: không xuất
    assert out.set_index("symbol")["rank"].to_dict() == {"BBB": 1.0, "AAA": 2.0}
    assert list(out["symbol"]) == ["BBB", "AAA"]


def test_spike_needs_both_value_and_price_move():
    out = scan_frame(_frame(_row("AAA", value_ratio20=4.0, ret_1=0.02),
                            _row("BBB", value_ratio20=2.0, ret_1=0.06)), SETTINGS)
    assert out.empty


def test_unsafe_spike_goes_to_watch_with_reasons():
    out = scan_frame(_frame(_row("ILL", avg_value20=2e8, **SPIKE),
                            _row("EXP", close=25.0, **SPIKE),
                            _row("NEW", listed_sessions=40, **SPIKE),
                            _row("BAD", **SPIKE)), SETTINGS)
    assert set(_groups(out).values()) == {"watch"}
    text = {r["symbol"]: explain(r, SETTINGS) for _, r in out.iterrows()}
    assert "thanh khoản 200 triệu/phiên < 1.0 tỷ" in text["ILL"]
    assert "100 cp = 2.50 triệu > vốn 2 triệu" in text["EXP"]
    assert "mới 40 phiên" in text["NEW"]
    assert "loại tay" in text["BAD"]
    assert out["rank"].isna().all()


def test_odd_lot_allows_expensive_stock():
    settings = {**SETTINGS, "capital": {**SETTINGS["capital"], "allow_odd_lot": True}}
    out = scan_frame(_frame(_row("EXP", close=25.0, **SPIKE)), settings)
    assert _groups(out) == {"EXP": "buy"}


def test_new_high_requires_up_day():
    out = scan_frame(_frame(_row("UP", breakout20=0.01, ret_1=0.01),
                            _row("DOWN", breakout20=0.01, ret_1=-0.01)), SETTINGS)
    assert _groups(out) == {"UP": "buy"}
    assert "vượt đỉnh 20 phiên" in explain(out.iloc[0], SETTINGS)


def test_down_flags_go_to_warn():
    out = scan_frame(_frame(_row("FLR", ret_1=-0.07, limit_down_streak=2, avg_value20=1e8),
                            _row("DMP", value_ratio20=5.0, ret_1=-0.05)), SETTINGS)
    assert _groups(out) == {"FLR": "warn", "DMP": "warn"}
    text = {r["symbol"]: explain(r, SETTINGS) for _, r in out.iterrows()}
    assert "giảm sàn 2 phiên liền" in text["FLR"]
    assert "chưa đạt" not in text["FLR"]                            # cảnh báo không kèm điều kiện mua
    assert "GTGD gấp 5.0 lần TB20" in text["DMP"]


def test_statuses_only_applied_when_given():
    frame = _frame(_row("WRN", **SPIKE), _row("NEW", **SPIKE), _row("OK", **SPIKE), _row("UNK", **SPIKE))
    assert set(_groups(scan_frame(frame, SETTINGS)).values()) == {"buy"}
    statuses = pd.Series({"WRN": "warning", "NEW": "special_limit", "OK": "normal"})   # UNK không có trong ảnh
    out = scan_frame(frame, SETTINGS, statuses)
    assert _groups(out) == {"OK": "buy", "WRN": "watch", "NEW": "watch", "UNK": "watch"}
    assert "trạng thái warning" in explain(out.set_index("symbol").loc["WRN"], SETTINGS)


def test_rank_is_per_day_and_scan_filters_date():
    d2 = DAY + pd.Timedelta(days=1)
    frame = _frame(_row("AAA", **SPIKE), _row("BBB", value_ratio20=8.0, ret_1=0.05),
                   _row("AAA", date=d2, value_ratio20=9.0, ret_1=0.05), _row("BBB", date=d2, **SPIKE))
    out = scan_frame(frame, SETTINGS)
    ranks = out.set_index(["date", "symbol"])["rank"]
    assert ranks[(DAY, "BBB")] == 1 and ranks[(d2, "AAA")] == 1
    one_day = scan(frame, d2, SETTINGS)
    assert set(one_day["date"]) == {d2} and list(one_day["symbol"]) == ["AAA", "BBB"]


def test_works_on_real_feature_table():
    """Cột cờ không được trùng tên cột đặc trưng (ví dụ breakout20)."""
    rng = np.random.default_rng(0)
    n = 200
    close = 15 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
    prices = pd.DataFrame({"date": pd.bdate_range("2024-01-01", periods=n), "open": close, "high": close,
                           "low": close, "close": close, "volume": rng.integers(50_000, 500_000, n)})
    feats = build_features({"AAA": prices}, prices, 5, 0.02)
    out = scan_frame(feats, SETTINGS)
    assert not out.columns.duplicated().any()
    assert {"breakout20", "new_high20", "group", "rank"} <= set(out.columns)
    assert len(out) > 0


def test_new_listings():
    def listed(n, end=DAY):
        dates = pd.bdate_range(end=end, periods=n)
        close = np.linspace(10, 12, n)
        return pd.DataFrame({"date": dates, "open": close, "high": close, "low": close, "close": close,
                             "volume": [1000] * n})

    prices = {"NEW": listed(3), "OLD": listed(100), "IDLE": listed(3, end=DAY - pd.Timedelta(days=3))}
    out = new_listings(prices, DAY, min_sessions=60)
    assert list(out["symbol"]) == ["NEW"]
    row = out.iloc[0]
    assert row["listed_sessions"] == 3
    assert row["ret_since_listing"] == pytest.approx(0.2)
    assert row["value"] == pytest.approx(12 * 1000 * 1000)
