"""P2: báo cáo quý có ngày công bố → yếu tố cơ bản đúng thời điểm."""
import numpy as np
import pandas as pd
import pytest

from src.data import fundamentals as fd
from src.research.fundamental_factors import FUND_NAMES, quarterly_metrics, symbol_fund_factors


def _fund(n=12, start_year=2021, lag=30, ni=100.0):
    rows = []
    for i in range(n):
        y, q = start_year + i // 4, i % 4 + 1
        end = pd.Period(year=y, quarter=q, freq="Q").end_time.normalize()
        rows.append({"year": y, "quarter": q, "end": end, "public_date": end + pd.Timedelta(days=lag),
                     "lag_assumed": False, "ni": ni + i, "revenue": 1000.0 + 10 * i, "gross_profit": 300.0,
                     "equity": 2000.0, "assets": 5000.0})
    return pd.DataFrame(rows)


def test_parse_and_combine_checks_dates():
    inc = fd.parse_section([{"yearReport": 2026, "lengthReport": 1, "publicDate": "2026-04-28T00:00:00", "isa22": 5.0},
                            {"yearReport": 2026, "lengthReport": 5, "publicDate": "2026-04-28T00:00:00", "isa22": 9.0},
                            {"yearReport": 2026, "lengthReport": 2, "publicDate": "2026-03-01T00:00:00", "isa22": 6.0},
                            {"yearReport": 2026, "lengthReport": 3, "publicDate": None, "isa22": 7.0}],
                           fd.FIELDS["INCOME_STATEMENT"])
    assert len(inc) == 3                                                    # bỏ dòng cả năm (lengthReport 5)
    bal = fd.parse_section([], fd.FIELDS["BALANCE_SHEET"])
    out = fd.combine(inc, bal, pd.Timestamp("2027-06-01"))
    q2 = out[out["quarter"] == 2].iloc[0]
    assert q2["lag_assumed"] and q2["public_date"] == q2["end"] + pd.Timedelta(days=fd.MISSING_LAG_DAYS)   # trước cuối quý: vô lý
    assert out[out["quarter"] == 3].iloc[0]["lag_assumed"]                  # thiếu ngày công bố
    assert not out[out["quarter"] == 1].iloc[0]["lag_assumed"]
    future = fd.combine(inc, bal, pd.Timestamp("2026-05-01"))
    assert set(future["quarter"]) == {1}                                    # quý chưa tới ngày (giả định) công bố: chưa có


def test_ttm_needs_four_consecutive_quarters():
    f = _fund(8)
    q = quarterly_metrics(f)
    assert q["ni_ttm"].isna().sum() == 3 and q["ni_ttm"].iloc[3] == pytest.approx(100 + 101 + 102 + 103)
    gap = quarterly_metrics(f.drop(index=4))                                # thiếu 1 quý: TTM qua lỗ hổng không tính
    assert gap["ni_ttm"].notna().sum() == 1                                 # chỉ Q4/2021; Q2–Q4/2022 có lỗ hổng trong cửa sổ
    assert q["rev_growth"].iloc[-1] == pytest.approx((4 * 1000 + 10 * (4 + 5 + 6 + 7)) / (4 * 1000 + 10 * (0 + 1 + 2 + 3)) - 1)
    assert q["leverage"].iloc[-1] == pytest.approx(2.5) and q["roa"].iloc[-1] == pytest.approx(q["ni_ttm"].iloc[-1] / 5000)


def test_no_lookahead_and_stale():
    f = _fund(8, start_year=2021, lag=30)
    dates = pd.Series(pd.bdate_range("2021-01-01", "2023-12-31"))
    mcap = pd.DataFrame({"date": dates, "mcap": 10000.0})
    out = symbol_fund_factors(dates, f, mcap)
    q4_2021_pub = pd.Timestamp("2021-12-31") + pd.Timedelta(days=30)        # công bố 30/01/2022
    on_pub = out[out["date"] == q4_2021_pub]
    after = out[out["date"] > q4_2021_pub].iloc[0]
    assert on_pub.empty or np.isnan(on_pub["ep"].iloc[0])                   # đúng ngày công bố: chưa dùng
    assert after["ep"] == pytest.approx((100 + 101 + 102 + 103) / 10000)    # ngày sau: dùng TTM 4 quý 2021
    assert out[out["date"] < pd.Timestamp("2022-01-31")]["ep"].isna().all()
    late = out[out["date"] > pd.Timestamp("2023-02-01") + pd.Timedelta(days=200)]
    assert late[FUND_NAMES].isna().all().all()                              # báo cáo cuối quá cũ: coi như không có


def test_banks_without_revenue():
    f = _fund(8).assign(revenue=0.0, gross_profit=0.0)
    q = quarterly_metrics(f)
    assert q["gpa"].isna().all() and q["rev_growth"].isna().all() and q["roe"].notna().any()


def test_microsecond_history_with_nanosecond_statements():
    f = _fund(8)
    dates = pd.Series(pd.bdate_range("2022-02-01", periods=2)).astype("datetime64[us]")
    out = symbol_fund_factors(dates, f, None)
    assert out.roa.notna().all()
