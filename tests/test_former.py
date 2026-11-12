"""P3: suy ra thời gian ở HOSE từ biên độ giá; lọc dòng theo khoảng thời gian."""
import numpy as np
import pandas as pd

from src.data import former
from src.research.survivorship import in_periods


def _prices(moves: np.ndarray, start="2020-01-01", volume=None) -> pd.DataFrame:
    dates = pd.bdate_range(start, periods=len(moves) + 1)
    close = 10 * np.cumprod(np.r_[1.0, 1 + moves])
    vol = np.full(len(dates), 1000) if volume is None else volume
    return pd.DataFrame({"date": dates, "open": close, "high": close, "low": close, "close": close, "volume": vol})


def _regime(n, limit, rng, hits=4, block=40):
    """n phiên dao động nhỏ; mỗi `block` phiên có `hits` phiên chạm biên độ `limit` (luân phiên tăng/giảm)."""
    m = rng.normal(0, 0.01, n)
    for s in range(0, n, block):
        size = min(block, n - s)
        idx = s + rng.choice(size, min(hits, size), replace=False)
        m[idx] = limit * np.where(np.arange(len(idx)) % 2 == 0, 1, -1) * 0.98
    return m


def test_quarters_hose_then_upcom():
    rng = np.random.default_rng(0)
    q = 63                                                                  # ~1 quý
    moves = np.r_[_regime(4 * q, 0.07, rng), _regime(4 * q, 0.15, rng)]    # 1 năm HOSE rồi 1 năm UPCoM
    df = _prices(moves)
    lab = former.fill_labels(former.quarter_labels(df))
    assert (lab.iloc[:3] == "HOSE").all() and (lab.iloc[-3:] == "OTHER").all()
    periods = former.hose_periods(df)
    assert len(periods) == 1
    start, end = periods[0]
    assert start == df["date"].iloc[0] and pd.Timestamp("2020-12-01") < end < pd.Timestamp("2021-02-15")


def test_calm_quarters_take_neighbour_label():
    rng = np.random.default_rng(1)
    q = 63
    moves = np.r_[_regime(q, 0.07, rng), rng.normal(0, 0.005, 2 * q), _regime(q, 0.07, rng)]
    lab = former.quarter_labels(_prices(moves))
    assert lab.isna().sum() >= 1                                            # quý yên ắng: chưa rõ
    assert (former.fill_labels(lab) == "HOSE").all()


def test_single_outlier_and_relisting_jump_ignored():
    rng = np.random.default_rng(2)
    moves = _regime(4 * 63, 0.07, rng)
    moves[30] = 0.12                                                        # 1 phiên lạ (lỗi dữ liệu): chưa đủ để kết luận
    df = _prices(moves)
    assert (former.fill_labels(former.quarter_labels(df)) == "HOSE").all()
    # nghỉ giao dịch 30 ngày rồi quay lại với một bước nhảy lớn: phiên đầu sau nghỉ không tính
    df2 = pd.concat([df.iloc[:100], df.iloc[130:].assign(close=lambda d: d["close"] * 1.3)])
    moves2 = former.daily_moves(df2)
    relist = df.iloc[130]["date"]
    assert relist not in set(moves2["date"]) and df.iloc[101]["date"] not in set(moves2["date"])
    assert len(moves2) == len(df2) - 2                                      # chỉ bỏ phiên đầu và phiên quay lại


def test_traded_only_drops_padding():
    df = _prices(np.zeros(9), volume=np.r_[np.full(6, 100), np.zeros(4)])
    assert len(former.traded_only(df)) == 6


def test_in_periods():
    rows = pd.DataFrame({"date": pd.to_datetime(["2020-01-02", "2020-06-01", "2021-01-04", "2020-06-01"]),
                         "symbol": ["A", "A", "A", "B"]})
    periods = pd.DataFrame({"symbol": ["A", "A"], "start": pd.to_datetime(["2020-01-01", "2020-12-01"]),
                            "end": pd.to_datetime(["2020-03-31", "2021-12-31"])})
    assert in_periods(rows, periods).tolist() == [True, False, True, False]


def test_candidates_from_listing():
    listing = pd.DataFrame({"symbol": ["AAA", "BBB", "CCC", "DDD", "VN30F2512", "bad sym"],
                            "type": ["STOCK", "STOCK", "STOCK", "ETF", "FU", "STOCK"],
                            "board": ["HSX", "UPCOM", "DELISTED", "HSX", "DELISTED", "DELISTED"]})
    assert former.candidates(listing) == ["BBB", "CCC"]
