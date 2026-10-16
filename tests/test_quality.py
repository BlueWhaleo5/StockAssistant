import pandas as pd

from src.data.quality import check


def _df(closes, dates=None):
    dates = dates or pd.bdate_range("2026-01-05", periods=len(closes))
    return pd.DataFrame({"date": pd.to_datetime(dates), "open": closes, "high": closes,
                         "low": closes, "close": closes, "volume": [1] * len(closes)})


def test_clean_data_ok():
    assert check(_df([100.0, 101.0, 102.0]), "FPT") == []


def test_detects_limit_breach_and_bad_price():
    issues = check(_df([100.0, 120.0, 0.0]), "FPT")
    assert any("biên độ" in i for i in issues)
    assert any("<= 0" in i for i in issues)


def test_index_skips_limit_check():
    assert check(_df([1000.0, 1100.0]), "VNINDEX") == []


def test_bad_range_lists_dates():
    df = _df([100.0, 101.0])
    df.loc[1, "low"] = 102.0
    issues = check(df, "VNINDEX")
    assert any("2026-01-06" in i and "high/low" in i for i in issues)


def test_gap_without_calendar():
    issues = check(_df([100.0, 100.0], ["2026-01-05", "2026-01-26"]), "FPT")
    assert any("khoảng trống" in i for i in issues)


def test_calendar_ignores_holidays_and_finds_missing_extra():
    cal = pd.DatetimeIndex(["2026-02-09", "2026-02-10", "2026-02-23", "2026-02-24"])  # nghỉ Tết ở giữa
    ok = _df([1.0] * 4, list(cal))
    assert check(ok, "FPT", cal) == []

    odd = _df([1.0] * 4, ["2026-02-09", "2026-02-21", "2026-02-23", "2026-02-24"])
    issues = check(odd, "FPT", cal)
    assert any("thiếu 1 phiên" in i and "2026-02-10" in i for i in issues)
    assert any("thừa 1 phiên" in i and "2026-02-21" in i for i in issues)
