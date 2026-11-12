"""P7: ràng buộc số mã mỗi ngành trong bộ mô phỏng danh mục."""
import pandas as pd

from src.backtest.screener import load_panel
from src.research.portfolio import simulate_topk

COSTS = {"fee_per_side": 0.0015, "sell_tax": 0.001, "min_hold_days": 2}
RANK = ["A1", "A2", "A3", "B1", "B2", "C1"]          # điểm giảm dần; A1-A3 cùng ngành A, B1-B2 ngành B
SECTORS = {"A1": "A", "A2": "A", "A3": "A", "B1": "B", "B2": "B", "C1": "C"}


def _held(max_per_sector=None, sectors=SECTORS, k=3):
    dates = pd.bdate_range("2024-01-01", periods=20)
    prices = {s: pd.DataFrame({"date": dates, "open": 10.0, "high": 10.0, "low": 10.0, "close": 10.0,
                               "volume": 1000}) for s in RANK}
    panel = load_panel(prices, dates)
    scores = pd.DataFrame([{"date": d, "symbol": s, "score": len(RANK) - i} for d in dates for i, s in enumerate(RANK)])
    overlay = pd.Series(range(20), index=dates) < 10              # phiên 10 trở đi đứng ngoài: bán hết
    _, trades, _ = simulate_topk(panel, scores, 30_000_000, COSTS, k, 1, 1, odd_lot=False, odd_slippage=0.0,
                                 overlay=overlay, sectors=sectors, max_per_sector=max_per_sector)
    return set(trades["symbol"])


def test_no_cap_takes_top_scores():
    assert _held() == {"A1", "A2", "A3"}
    assert _held(max_per_sector=None) == _held(max_per_sector=1, sectors=None)   # thiếu một trong hai: không ràng buộc


def test_cap_one_per_sector():
    assert _held(max_per_sector=1) == {"A1", "B1", "C1"}


def test_cap_two_per_sector():
    assert _held(max_per_sector=2) == {"A1", "A2", "B1"}


def test_unknown_sector_not_capped():
    partial = {"A1": "A", "A2": "A"}                              # A3, B*, C1 không rõ ngành
    assert _held(max_per_sector=1, sectors=partial) == {"A1", "A3", "B1"}
