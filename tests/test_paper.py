"""Sổ lệnh ảo phải cho kết quả giống hệt bộ mô phỏng của nghiên cứu (cùng luật khớp lệnh)."""
import json

import numpy as np
import pandas as pd
import pytest

from src.backtest.screener import load_panel
from src.paper.engine import Book, Quote
from src.paper.live import cutoff
from src.research.portfolio import simulate_topk

COSTS = {"fee_per_side": 0.0015, "sell_tax": 0.001, "min_hold_days": 2}


def _market(n=160, symbols=8, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-01", periods=n)
    prices = {}
    for s in range(symbols):
        ret = np.clip(rng.normal(0, 0.03, n), -0.07, 0.07)
        ret[rng.random(n) < 0.03] = 0.069                            # thỉnh thoảng tăng trần
        ret[rng.random(n) < 0.03] = -0.069                           # thỉnh thoảng giảm sàn
        close = 10 * np.exp(np.cumsum(ret)) * (1 + s)
        open_ = np.r_[close[0], close[:-1]] * (1 + rng.normal(0, 0.005, n))
        high, low = np.maximum(open_, close), np.minimum(open_, close)
        locked = np.abs(ret) >= 0.069                                # trần/sàn cả phiên: O=H=L=C
        open_[locked] = high[locked] = low[locked] = close[locked]
        df = pd.DataFrame({"date": dates, "open": open_, "high": high, "low": low, "close": close,
                           "volume": rng.integers(0, 5, n) * 1000})  # có phiên khối lượng 0
        prices[f"S{s}"] = df.drop(index=rng.choice(n, 6, replace=False)).reset_index(drop=True)   # mất vài phiên
    return dates, prices


def _drive(panel, scores, capital, k, rebalance, buffer, overlay):
    """Chạy Book từng phiên trên đúng dữ liệu của panel; lưu/nạp lại trạng thái giữa chừng."""
    book = Book("t", capital, k=k, rebalance=rebalance, buffer=buffer)
    s = scores.assign(i=panel.dates.get_indexer(scores["date"])).sort_values(["i", "score"], ascending=[True, False])
    by_day = s.groupby("i")["symbol"].apply(list).to_dict()
    nan = lambda x: None if np.isnan(x) else float(x)  # noqa: E731
    equity = []
    for i, d in enumerate(panel.dates):
        ds = f"{d:%Y-%m-%d}"
        if i > 0:
            syms = set(book.positions) | set(book.to_sell) | set(book.to_buy)
            quotes = {}
            for sym in syms:
                j = panel.col[sym]
                quotes[sym] = Quote(nan(panel.open[i, j]), nan(panel.high[i, j]), nan(panel.low[i, j]),
                                    0 if np.isnan(panel.volume[i, j]) else panel.volume[i, j], nan(panel.prev_close[i, j]))
            book.fill(ds, quotes, COSTS)
        equity.append(book.mark(ds, {sym: nan(panel.close_ffill[i, panel.col[sym]]) for sym in book.positions}))
        book.decide(by_day.get(i, []), bool(overlay.iloc[i]))
        if i % 7 == 3:
            book = Book.from_dict(json.loads(json.dumps(book.to_dict())))
    return pd.Series(equity, index=panel.dates)


@pytest.mark.parametrize("k,rebalance,buffer,seed", [(3, 5, 2, 0), (1, 3, 1, 1), (5, 10, 2, 2)])
def test_book_matches_research_simulator(k, rebalance, buffer, seed):
    dates, prices = _market(seed=seed)
    panel = load_panel(prices, dates)
    rng = np.random.default_rng(seed + 10)
    rows = [{"date": d, "symbol": s, "score": rng.random()} for d in dates for s in prices if rng.random() < 0.8]
    scores = pd.DataFrame(rows)
    overlay = pd.Series(np.where((np.arange(len(dates)) // 25) % 3 == 2, False, True), index=dates)
    expected, _, stats = simulate_topk(panel, scores, 50_000_000, COSTS, k, rebalance, buffer, odd_lot=False,
                                       odd_slippage=0.0, overlay=overlay)
    got = _drive(panel, scores, 50_000_000, k, rebalance, buffer, overlay)
    assert stats["avg_positions"] > 0.5                               # thật sự có giao dịch
    pd.testing.assert_series_equal(got, expected, check_names=False, rtol=1e-12)


def test_predictions_logged_then_actuals_filled_and_live_ic():
    import sqlite3

    from src.paper.live import live_ic, log_predictions, update_actuals
    from src.storage.db import SCHEMA

    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    days = pd.bdate_range("2026-01-05", periods=3)
    rows = []
    for d in days:
        scores = pd.DataFrame({"symbol": [f"S{i}" for i in range(12)], "score": np.arange(12, 0, -1.0)})
        log_predictions(conn, d, scores, k=5, version="rank_test")
        rows += [{"date": d, "symbol": f"S{i}", "fwd_ret_10": (12 - i) / 100} for i in range(12)]
    data = pd.DataFrame(rows)
    data.loc[data["date"] == days[-1], "fwd_ret_10"] = np.nan           # phiên cuối chưa đủ 10 phiên
    assert update_actuals(conn, data, 10) == 24
    assert conn.execute("SELECT COUNT(*) FROM predictions WHERE actual_return IS NULL").fetchone()[0] == 12
    assert conn.execute("SELECT SUM(signal) FROM predictions").fetchone()[0] == 15   # top 5 mỗi ngày
    ic = live_ic(conn)
    assert ic["days"] == 2 and ic["mean"] == pytest.approx(1.0)


def test_new_portfolio_replay_matches_running_from_start():
    """Danh mục thêm sau (danh mục bóng) chạy lại bằng xếp hạng đã lưu phải giống hệt như có mặt từ đầu."""
    import sqlite3

    from src.paper.live import Market, _record, add_new_books, log_predictions, new_book, process, stored_ranking
    from src.storage.db import SCHEMA

    class FakeMarket(Market):
        def __init__(self, frames):
            self.cache = frames

    dates, prices = _market(n=60, seed=3)
    market = FakeMarket({sym: df.set_index("date") for sym, df in prices.items()})
    cfgs = {"main": {"k": 2, "rebalance": 10, "buffer": 2}, "shadow": {"k": 2, "rebalance": 3, "buffer": 2}}
    s = {"paper": {"start_capital": 50_000_000, "portfolios": cfgs}, "costs": COSTS}
    rng = np.random.default_rng(7)
    daily_scores = [pd.DataFrame({"symbol": list(prices), "score": rng.random(len(prices))})
                    .sort_values("score", ascending=False) for _ in dates]

    def run(names):
        conn = sqlite3.connect(":memory:")
        conn.executescript(SCHEMA)
        books = {n: new_book(n, cfgs[n], 50_000_000) for n in names}
        for i, d in enumerate(dates):
            log_predictions(conn, d, daily_scores[i], k=2, version="v1")
            ranked = list(daily_scores[i]["symbol"])
            assert stored_ranking(conn, d) == ranked
            for n, b in books.items():
                fills, eq, in_mkt = process(b, cfgs[n], d, market, ranked, COSTS, first=i == 0)
                _record(conn, b, d, fills, eq, in_mkt)
        return conn, books

    conn_full, books_full = run(["main", "shadow"])
    conn_late, books_late = run(["main"])
    assert add_new_books(conn_late, books_late, s, market) == ["shadow"]
    assert add_new_books(conn_late, books_late, s, market) == []            # chạy lại không thêm lần nữa
    q = "SELECT date, equity, cash, positions FROM paper_equity WHERE portfolio = 'shadow' ORDER BY date"
    full, late = conn_full.execute(q).fetchall(), conn_late.execute(q).fetchall()
    assert len(full) == len(dates) and late == full
    qf = "SELECT date, symbol, side, shares, price FROM paper_fills WHERE portfolio = 'shadow' ORDER BY id"
    assert conn_late.execute(qf).fetchall() == conn_full.execute(qf).fetchall()
    assert len(conn_full.execute(qf).fetchall()) > 4                         # thật sự có giao dịch
    assert books_late["shadow"].to_dict() == books_full["shadow"].to_dict()


def test_cutoff_waits_for_close():
    s = {"paper": {"data_ready_hour": 15}}
    assert cutoff(s, pd.Timestamp("2026-11-04 10:00")) == pd.Timestamp("2026-11-03")
    assert cutoff(s, pd.Timestamp("2026-11-04 15:30")) == pd.Timestamp("2026-11-04")


def test_round_lots_and_t2():
    book = Book("t", 10_000_000, k=2, rebalance=1, buffer=1)
    book.decide(["A", "B"], True)
    fills = book.fill("d1", {"A": Quote(25.0, 25.0, 25.0, 1000, 25.0), "B": Quote(60.0, 60.0, 60.0, 1000, 60.0)}, COSTS)
    shares = {f["symbol"]: f["shares"] for f in fills}
    # 5 triệu mỗi mã: A 25.000 đ → 199 cp trước làm tròn → 1 lô; B 60.000 đ → 83 cp → không đủ 1 lô, bỏ qua
    assert shares == {"A": 100}
    book.mark("d1", {"A": 25.0})
    book.decide(["C"], True)                                          # A rơi khỏi danh sách → bán
    assert book.fill("d2", {"A": Quote(25.0, 25.0, 25.0, 1000, 25.0)}, COSTS) == []   # chưa đủ T+2
    assert book.fill("d3", {"A": Quote(26.0, 26.0, 26.0, 1000, 25.0)}, COSTS)[0]["side"] == "sell"
