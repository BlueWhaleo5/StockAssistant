"""Test công cụ nghiên cứu: yếu tố không nhìn tương lai, phân tích yếu tố, danh mục k mã, Deflated Sharpe."""
import numpy as np
import pandas as pd
import pytest

from src.backtest.screener import load_panel
from src.research.analysis import daily_rank_ic, quantile_excess, top_turnover
from src.research.factors import FACTOR_NAMES, compute_factors
from src.research.portfolio import deflated_sharpe, simulate_topk

DATES = pd.bdate_range("2025-01-06", periods=12)
FREE = {"fee_per_side": 0.0, "sell_tax": 0.0, "min_hold_days": 2}
COSTS = {"fee_per_side": 0.001, "sell_tax": 0.001, "min_hold_days": 2}


def _prices(n=300, seed=0):
    rng = np.random.default_rng(seed)
    close = 20 * np.exp(np.cumsum(rng.normal(0, 0.02, n)))
    open_ = close * (1 + rng.normal(0, 0.004, n))
    return pd.DataFrame({"date": pd.bdate_range("2023-01-02", periods=n), "open": open_,
                         "high": np.maximum(open_, close) * 1.01, "low": np.minimum(open_, close) * 0.99,
                         "close": close, "volume": rng.integers(1000, 9000, n)})


def test_factors_no_lookahead():
    prices = {"A": _prices(seed=1).drop(index=[40, 41]).reset_index(drop=True), "B": _prices(seed=2)}
    cal = pd.DatetimeIndex(_prices()["date"])
    full = compute_factors(prices, cal).set_index(["date", "symbol"])
    for t in cal[130::23]:
        cut = compute_factors({k: v[v["date"] <= t] for k, v in prices.items()}, cal[cal <= t])
        cut = cut.set_index(["date", "symbol"])
        for sym in ["A", "B"]:
            if (t, sym) in full.index:
                pd.testing.assert_series_equal(cut.loc[(t, sym), FACTOR_NAMES], full.loc[(t, sym), FACTOR_NAMES],
                                               check_names=False)


def test_rank_ic_and_quantiles():
    rng = np.random.default_rng(0)
    rows = []
    for d in pd.bdate_range("2024-01-01", periods=30):
        f = rng.normal(size=50)
        for i, v in enumerate(f):
            rows.append({"date": d, "symbol": f"S{i}", "f": v, "ret": v * 0.01, "noise": rng.normal()})
    df = pd.DataFrame(rows)
    assert daily_rank_ic(df, "f", "ret").round(10).eq(1.0).all()
    assert daily_rank_ic(df.assign(f=-df["f"]), "f", "ret").round(10).eq(-1.0).all()
    assert abs(daily_rank_ic(df, "noise", "ret").mean()) < 0.1
    qx = quantile_excess(df, "f", "ret").mean()
    assert list(qx.index) == [1, 2, 3, 4, 5] and qx.is_monotonic_increasing
    assert abs(qx.mean()) < 1e-12                                    # vượt trội so với trung bình ngày
    assert top_turnover(df, "f", step=1) > 0.5                       # yếu tố ngẫu nhiên mỗi ngày: đổi nhiều


def _stock(closes, opens=None, highs=None, volumes=None):
    closes = np.asarray(closes, dtype=float)
    opens = np.asarray(opens if opens is not None else closes, dtype=float)
    return pd.DataFrame({"date": DATES[:len(closes)], "open": opens,
                         "high": highs if highs is not None else np.maximum(opens, closes),
                         "low": np.minimum(opens, closes), "close": closes,
                         "volume": volumes if volumes is not None else [1000] * len(closes)})


def _scores(day_rows):
    return pd.DataFrame([{"date": DATES[i], "symbol": s, "score": sc} for i, s, sc in day_rows])


def test_topk_buys_equal_weight_odd_lots_and_keeps_within_buffer():
    a, b, c = _stock([10.0] * 8), _stock([20.0] * 8), _stock([5.0] * 8)
    panel = load_panel({"A": a, "B": b, "C": c}, DATES[:8])
    # ngày 0: A, B tốt nhất; ngày 2: C vượt B nhưng B vẫn trong top 2*2 → giữ (buffer = 2)
    scores = _scores([(0, "A", 3), (0, "B", 2), (0, "C", 1), (2, "C", 3), (2, "A", 2), (2, "B", 1)])
    eq, trades, stats = simulate_topk(panel, scores, 1_000_000, FREE, k=2, rebalance=2, buffer=2, odd_slippage=0)
    # mỗi mã ~500.000 đồng: A 10.000 đ → 50 cp, B 20.000 đ → 25 cp (lô lẻ)
    assert trades.empty and stats["avg_positions"] > 1.5
    assert eq.iloc[-1] == pytest.approx(1_000_000)

    eq2, trades2, _ = simulate_topk(panel, scores, 1_000_000, FREE, k=2, rebalance=2, buffer=1, odd_slippage=0)
    assert list(trades2["symbol"]) == ["B"]                          # không có đệm: B rơi khỏi top 2 → bán


def test_topk_round_lots_only_and_slippage():
    a = _stock([30.0] * 5)
    panel = load_panel({"A": a}, DATES[:5])
    eq, _, stats = simulate_topk(panel, _scores([(0, "A", 1)]), 2_000_000, FREE, k=1, rebalance=20, odd_lot=False)
    assert stats["avg_positions"] == 0                                # 100 cp = 3 triệu > vốn
    eq, _, stats = simulate_topk(panel, _scores([(0, "A", 1)]), 2_000_000, COSTS, k=1, rebalance=20,
                                 odd_slippage=0.01)
    shares = int(2_000_000 // (30_000 * 1.011))                       # 65 cp lô lẻ
    cost = shares * 30_000 * (1 + 0.001 + 0.01 * (shares % 100) / shares)
    assert eq.iloc[-1] == pytest.approx(2_000_000 - cost + shares * 30_000)


def test_topk_floor_lock_delays_sell_and_overlay_exits():
    a = _stock([10.0, 10.0, 10.0, 10.0, 9.3, 9.0, 9.0], highs=[10, 10, 10, 10, 9.3, 9.2, 9.0],
               opens=[10, 10, 10, 10, 9.3, 9.1, 9.0])
    b = _stock([10.0] * 7)
    panel = load_panel({"A": a, "B": b}, DATES[:7])
    scores = _scores([(0, "A", 2), (3, "B", 2)])                     # ngày 3: A rơi khỏi danh sách → bán ngày 4
    _, trades, stats = simulate_topk(panel, scores, 1_000_000, FREE, k=1, rebalance=3, buffer=1)
    assert trades.iloc[0]["exit_date"] == DATES[5]                    # ngày 4 sàn cả phiên → bán ngày 5
    assert stats["stuck_sell_days"] == 1

    overlay = pd.Series([True, True, False, False, False, False, False], index=DATES[:7])
    _, trades, stats = simulate_topk(panel, _scores([(0, "A", 2)]), 1_000_000, FREE, k=1, rebalance=20,
                                     overlay=overlay)
    assert trades.iloc[0]["exit_date"] == DATES[3]                    # tín hiệu ra ngày 2 → bán ngày 3 (đã đủ T+2)


def test_deflated_sharpe_penalizes_many_trials():
    rng = np.random.default_rng(0)
    r = pd.Series(rng.normal(0.001, 0.01, 1000))
    one = deflated_sharpe(r, [r.mean() / r.std()])
    many = deflated_sharpe(r, list(rng.normal(0, 0.03, 200)) + [r.mean() / r.std()])
    assert 0.9 < one <= 1 and many < one
