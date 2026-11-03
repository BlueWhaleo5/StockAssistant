"""Test mô phỏng một vị thế của backtest bộ lọc, tính tay trên dữ liệu nhỏ."""
import numpy as np
import pandas as pd
import pytest

from src.backtest.screener import (drop_top_return, forward_returns, load_panel, simulate_portfolio,
                                   yearly_returns)

DATES = pd.bdate_range("2025-01-06", periods=12)
COSTS = {"fee_per_side": 0.001, "sell_tax": 0.001, "min_hold_days": 2}
FREE = {"fee_per_side": 0.0, "sell_tax": 0.0, "min_hold_days": 2}


def _stock(closes, opens=None, highs=None, lows=None, volumes=None):
    closes = np.asarray(closes, dtype=float)
    opens = np.asarray(opens if opens is not None else closes, dtype=float)
    return pd.DataFrame({"date": DATES[:len(closes)], "open": opens,
                         "high": highs if highs is not None else np.maximum(opens, closes),
                         "low": lows if lows is not None else np.minimum(opens, closes),
                         "close": closes, "volume": volumes if volumes is not None else [1000] * len(closes)})


def _cand(*rows):
    return pd.DataFrame([{"date": DATES[i], "symbol": s, "score": sc} for i, s, sc in rows])


def test_buy_next_open_sell_after_hold_with_lots_and_costs():
    # AAA: tín hiệu ngày 0, mua mở cửa ngày 1 giá 10 (nghìn đồng), giữ 3 phiên, bán mở cửa ngày 4 giá 12.
    aaa = _stock([9.6, 10.5, 11, 11.5, 12.5, 12.5], opens=[9.6, 10, 10.6, 11.2, 12, 12.4])
    panel = load_panel({"AAA": aaa}, DATES[:6])
    equity, trades, stats = simulate_portfolio(panel, _cand((0, "AAA", 1.0)), capital=2_500_000,
                                               lot_size=100, costs=COSTS, hold_days=3)
    t = trades.iloc[0]
    per_lot = 10 * 1000 * 100 * 1.001                  # 1.001.000 đồng một lô
    assert t["entry_date"] == DATES[1] and t["exit_date"] == DATES[4] and t["sessions"] == 3
    assert t["entry_value"] == pytest.approx(2 * per_lot)            # 2 lô, phần lẻ để không
    proceeds = 200 * 12 * 1000 * (1 - 0.002)
    assert t["net_return"] == pytest.approx(proceeds / (2 * per_lot) - 1)
    assert equity.iloc[-1] == pytest.approx(2_500_000 - 2 * per_lot + proceeds)
    assert t["entry_gap"] == pytest.approx(10 / 9.6 - 1)              # +4,2%: mua đuổi
    assert stats["chase_rate"] == 1.0 and stats["avg_invested"] == pytest.approx(2 * per_lot / 2_500_000)
    assert equity.iloc[0] == 2_500_000


def test_min_hold_enforced():
    aaa = _stock([10.0] * 6)
    panel = load_panel({"AAA": aaa}, DATES[:6])
    _, trades, _ = simulate_portfolio(panel, _cand((0, "AAA", 1.0)), 2_000_000, 100, FREE, hold_days=1)
    assert trades.iloc[0]["sessions"] == 2                          # T+2 dù hold_days = 1


def test_ceiling_locked_top_candidate_skipped():
    # TOP trần cả phiên ngày 1 (thấp nhất vẫn +7%): không mua được, lấy mã thứ hai.
    top = _stock([10.0, 10.7, 10.7, 10.7], opens=[10, 10.7, 10.7, 10.7], lows=[10, 10.7, 10.7, 10.7])
    second = _stock([10.0, 10.0, 10.0, 10.0])
    panel = load_panel({"TOP": top, "SEC": second}, DATES[:4])
    _, trades, stats = simulate_portfolio(panel, _cand((0, "TOP", 9.0), (0, "SEC", 1.0)), 2_000_000, 100,
                                          FREE, hold_days=2)
    assert trades.iloc[0]["symbol"] == "SEC"
    assert stats["blocked_top"] == 1


def test_not_traded_or_unaffordable_skipped():
    idle = _stock([10.0] * 4, volumes=[1000, 0, 1000, 1000])        # không giao dịch ngày 1
    pricey = _stock([30.0] * 4)                                      # 100 cp = 3 triệu > vốn
    ok = _stock([10.0] * 4)
    panel = load_panel({"IDLE": idle, "PRICEY": pricey, "OK": ok}, DATES[:4])
    _, trades, _ = simulate_portfolio(panel, _cand((0, "IDLE", 3), (0, "PRICEY", 2), (0, "OK", 1)),
                                      2_000_000, 100, FREE, hold_days=2)
    assert list(trades["symbol"]) == ["OK"]


def test_floor_locked_exit_is_postponed():
    # Mua ngày 1 giá 10; đến hạn bán ngày 3 nhưng sàn cả phiên (cao nhất −7%): kẹt, bán ngày 4.
    closes = [10.0, 10.0, 10.0, 9.3, 9.0, 9.0]
    highs = [10, 10, 10, 9.3, 9.2, 9.0]
    aaa = _stock(closes, opens=[10, 10, 10, 9.3, 9.1, 9.0], highs=highs)
    panel = load_panel({"AAA": aaa}, DATES[:6])
    _, trades, stats = simulate_portfolio(panel, _cand((0, "AAA", 1.0)), 2_000_000, 100, FREE, hold_days=2)
    t = trades.iloc[0]
    assert t["exit_date"] == DATES[4] and t["exit_price"] == 9.1 and t["stuck_sessions"] == 1
    assert stats["stuck_trades"] == 1 and stats["stuck_sessions"] == 1


def test_no_new_entry_while_holding_and_rebuy_same_day_as_exit():
    a = _stock([10.0] * 8)
    b = _stock([10.0] * 8)
    panel = load_panel({"A": a, "B": b}, DATES[:8])
    cand = _cand((0, "A", 1), (1, "B", 1), (2, "B", 1))
    _, trades, _ = simulate_portfolio(panel, cand, 2_000_000, 100, FREE, hold_days=2)
    # A mua ngày 1, bán mở cửa ngày 3; tín hiệu B ngày 2 → mua B ngay ngày 3; tín hiệu B ngày 1 bị bỏ qua.
    assert list(trades["symbol"]) == ["A", "B"]
    assert trades.iloc[1]["entry_date"] == DATES[3] == trades.iloc[0]["exit_date"]


def test_open_position_closed_at_end():
    aaa = _stock([10.0, 10.0, 11.0])
    panel = load_panel({"AAA": aaa}, DATES[:3])
    equity, trades, _ = simulate_portfolio(panel, _cand((0, "AAA", 1.0)), 2_000_000, 100, FREE, hold_days=5)
    t = trades.iloc[0]
    assert t["exit_date"] == DATES[2] and t["exit_price"] == 11.0
    assert equity.iloc[-1] == pytest.approx(2_000_000 + 200 * 1000 * 1.0)


def test_mark_to_market_uses_last_close_when_no_row():
    aaa = _stock([10.0, 10.0, 12.0, 12.0, 12.0]).drop(index=3)       # không có dòng ngày 3
    panel = load_panel({"AAA": aaa}, DATES[:5])
    equity, _, _ = simulate_portfolio(panel, _cand((0, "AAA", 1.0)), 2_000_000, 100, FREE, hold_days=10)
    assert equity.iloc[3] == pytest.approx(2_000_000 + 200 * 1000 * 2.0)


def test_forward_returns_open_and_close():
    aaa = _stock([10.0, 10.5, 11.0, 12.0, 12.0], opens=[10, 11, 11, 11.5, 13.2])
    panel = load_panel({"AAA": aaa}, DATES[:5])
    rows = pd.DataFrame({"date": [DATES[0], DATES[3]], "symbol": ["AAA", "AAA"]})
    r = forward_returns(panel, rows, horizon=2)
    assert list(r.index) == list(rows.index)
    assert r.iloc[1].isna().all()                                     # tín hiệu ngày 3 chưa đủ phiên
    assert r.iloc[0]["open_to_open"] == pytest.approx(11.5 / 11 - 1)  # mở cửa ngày 1 → mở cửa ngày 3
    assert r.iloc[0]["close_to_close"] == pytest.approx(11.0 / 10 - 1)


def test_drop_top_return_and_yearly():
    trades = pd.DataFrame({"net_return": [0.5, 0.1, -0.1, 0.3]})
    assert drop_top_return(trades) == pytest.approx(1.1 * 0.9 - 1)
    eq = pd.Series([100.0, 110.0, 121.0, 108.9],
                   index=pd.to_datetime(["2024-01-02", "2024-12-31", "2025-06-30", "2025-12-31"]))
    years = yearly_returns(eq)
    assert years["2024"] == pytest.approx(0.1) and years["2025"] == pytest.approx(108.9 / 110 - 1)
