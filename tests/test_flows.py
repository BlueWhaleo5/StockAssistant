"""P1: đọc số liệu VCI IQ và tính yếu tố dòng tiền."""
import numpy as np
import pandas as pd
import pytest

from src.data import flows
from src.data.sources._http import SourceError
from src.research.flow_factors import FLOW_NAMES, symbol_flow_factors


def _content(n=3):
    return [{"tradingDate": f"2026-11-{10 - i:02d}T00:00:00", "foreignBuyValueTotal": 100.0 + i,
             "foreignSellValueTotal": 50.0, "foreignCurrentRoom": 40.0, "foreignTotalRoom": 100.0,
             "foreignOwnedPercentage": 0.3, "totalShares": 1e6, "marketCap": 1e9, "totalValue": 1000.0,
             "totalDealValue": 0.0, "totalBuyTradeVolume": 30.0, "totalSellTradeVolume": 10.0,
             "totalBuyUnmatchedVolume": 5.0, "totalSellUnmatchedVolume": 15.0} for i in range(n)]


def test_parse_and_sanity():
    df = flows.parse(_content())
    assert list(df.columns) == flows.COLUMNS and df["f_buy"].tolist() == [100.0, 101.0, 102.0]
    out = flows.sanity(df, "AAA", pd.Timestamp("2026-11-12"))
    assert out["date"].is_monotonic_increasing                             # nguồn trả mới nhất trước
    with pytest.raises(SourceError):
        flows.sanity(df.assign(f_sell=-1.0), "AAA", pd.Timestamp("2026-11-12"))
    with pytest.raises(SourceError):
        flows.sanity(df, "AAA", pd.Timestamp("2026-11-01"))               # ngày ở tương lai
    with pytest.raises(SourceError):
        flows.sanity(df.assign(f_own_pct=30.0), "AAA", pd.Timestamp("2026-11-12"))   # phần trăm sai đơn vị
    many = flows.parse(_content(9))
    big = pd.concat([many.assign(date=many["date"] - pd.Timedelta(days=10 * k)) for k in range(20)], ignore_index=True)
    big.loc[3, "f_own_pct"] = -0.2                                        # 1 phiên lỗi / 180: chỉ bỏ giá trị đó
    ok = flows.sanity(big, "AAA", pd.Timestamp("2026-11-12"))
    assert len(ok) == len(big) and ok["f_own_pct"].isna().sum() == 1 and ok["f_buy"].notna().all()


def test_flow_factors_values_and_no_lookahead():
    dates = pd.bdate_range("2025-01-01", periods=40)
    price = pd.DataFrame({"date": dates, "volume": 100})
    price.loc[5, "volume"] = 0                                             # phiên không giao dịch: bỏ
    rng = np.random.default_rng(0)
    flow = pd.DataFrame({"date": dates, "f_buy": rng.random(40) * 10, "f_sell": rng.random(40) * 10,
                         "f_room": 40.0, "f_room_total": 100.0, "f_own_pct": np.linspace(0.2, 0.3, 40),
                         "shares": 1e6, "mcap": 1e9, "value": 100.0, "deal_value": 10.0,
                         "buy_orders": 30.0, "sell_orders": 10.0, "buy_unmatched": 5.0, "sell_unmatched": 15.0})
    out = symbol_flow_factors(price, flow)
    assert len(out) == 39 and dates[5] not in set(out["date"])
    assert set(FLOW_NAMES) <= set(out.columns)
    last = out.iloc[-1]
    f = flow[flow["date"].isin(out["date"])].reset_index(drop=True)
    net = (f["f_buy"] - f["f_sell"]).tail(5).sum()
    assert last["fnet_5"] == pytest.approx(net / 500)
    assert last["froom_used"] == pytest.approx(0.6) and last["deal_share_20"] == pytest.approx(0.1)
    assert last["order_imb_5"] == pytest.approx(0.5) and last["unmatched_imb"] == pytest.approx(-0.5)
    assert last["size"] == pytest.approx(-np.log(1e9)) and last["turnover_20"] == pytest.approx(2000 / 1e9)
    # đổi số liệu tương lai không làm đổi yếu tố hôm nay
    flow2 = flow.copy()
    flow2.loc[30:, "f_buy"] = 1e6
    out2 = symbol_flow_factors(price, flow2)
    pd.testing.assert_frame_equal(out.iloc[:29], out2.iloc[:29])
