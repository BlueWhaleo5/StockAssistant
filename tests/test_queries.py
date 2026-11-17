"""Truy vấn SQL phải cho cùng kết quả với bản pandas đang dùng trong hệ thống."""
import sqlite3

import numpy as np
import pandas as pd
import pytest

from daily_run import health_warnings
from src.paper.live import live_ic
from src.storage.db import SCHEMA
from src.storage.queries import names, run

TODAY = pd.Timestamp("2026-11-04")                                     # ngay sau các lần chạy giả định


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    c.executescript(SCHEMA)
    yield c
    c.close()


def _fill_predictions(conn, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2026-01-05", periods=6)
    rows = []
    for i, d in enumerate(days):
        n = 6 if i == 2 else 40                                        # ngày 3 chỉ có 6 mã: dưới ngưỡng 10
        prob = rng.random(n)
        ret = np.round(rng.normal(0, 0.05, n), 2)                      # làm tròn → nhiều giá trị trùng
        ret[:5] = 0.0                                                  # và nhiều lợi nhuận đúng bằng 0
        if i == 4:
            prob[:], ret[:] = 0.5, 0.0                                 # ngày suy biến: mọi giá trị bằng nhau → bỏ qua
        rows += [(f"{d:%Y-%m-%d}", f"S{j}", float(prob[j]), 0, "v1", float(ret[j])) for j in range(n)]
    rows.append(("2026-01-12", "PENDING", 0.9, 0, "v1", None))              # chưa có kết quả thật: không tính
    conn.executemany("INSERT INTO predictions VALUES (?, ?, ?, ?, ?, ?)", rows)


def test_names():
    assert names() == ["equity_weekly", "live_ic", "run_streaks"]
    with pytest.raises(ValueError):
        run("../../etc/passwd", sqlite3.connect(":memory:"))


def test_live_ic_sql_matches_pandas(conn):
    _fill_predictions(conn)
    sql = run("live_ic", conn).set_index("trade_date")["rank_ic"]
    expected = live_ic(conn)["series"]
    assert len(sql) == len(expected) == 4                              # bỏ ngày ít mã và ngày suy biến
    pd.testing.assert_series_equal(sql, expected, check_names=False, check_index_type=False, rtol=1e-9)


def test_live_ic_keeps_model_versions_apart(conn):
    _fill_predictions(conn)
    # cùng ngày có thêm dự đoán của phiên bản khác, chỉ ngược chiều: không được trộn với v1
    rows = conn.execute("SELECT trade_date, symbol, probability, actual_return FROM predictions "
                        "WHERE trade_date = '2026-01-05'").fetchall()
    conn.executemany("INSERT INTO predictions VALUES (?, ?, ?, 0, 'v2', ?)", [(d, s, 1 - p, r) for d, s, p, r in rows])
    out = run("live_ic", conn)
    d1 = out[out["trade_date"] == "2026-01-05"].set_index("model_version")["rank_ic"]
    assert d1["v1"] == pytest.approx(-d1["v2"])


def test_equity_weekly(conn):
    days = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10"]
    eq = [10.0, 10.4, 10.2, 9.8, 10.3, 10.1, 10.6]                      # triệu đồng
    conn.executemany("INSERT INTO paper_equity VALUES ('A', ?, ?, 0, 0, 1)", [(d, v * 1e6) for d, v in zip(days, eq)])
    out = run("equity_weekly", conn, start_capital=10e6).set_index("week_start")
    w1, w2 = out.loc["2026-11-02"], out.loc["2026-11-09"]
    assert (w1["sessions"], w1["first_date"], w1["last_date"]) == (5, "2026-11-02", "2026-11-06")
    assert w1["end_equity"] == pytest.approx(10.3e6) and w1["week_return"] == pytest.approx(0.03)     # so với vốn đầu
    assert w1["worst_drawdown"] == pytest.approx(9.8 / 10.4 - 1)                                       # đỉnh 10,4 → đáy 9,8
    assert w2["week_return"] == pytest.approx(10.6 / 10.3 - 1)                                         # so với cuối tuần trước
    assert w2["worst_drawdown"] == pytest.approx(10.1 / 10.4 - 1)                                      # đỉnh chạy vẫn là 10,4


def test_equity_weekly_week_starts_on_monday_across_year_end(conn):
    for d, v in [("2026-12-31", 10.0), ("2027-01-01", 10.1), ("2027-01-04", 10.2)]:      # thứ Năm, thứ Sáu, thứ Hai
        conn.execute("INSERT INTO paper_equity VALUES ('A', ?, ?, 0, 0, 1)", (d, v * 1e6))
    out = run("equity_weekly", conn)
    assert out["week_start"].tolist() == ["2026-12-28", "2027-01-04"] and out["sessions"].tolist() == [2, 1]


def _runs(conn, statuses):
    conn.executemany("INSERT INTO runs (started_at, status) VALUES (?, ?)",
                     [(f"2026-11-{i + 1:02d}T15:30:00+07:00", s) for i, s in enumerate(statuses)])


def test_run_streaks_match_health_warnings(conn):
    _runs(conn, ["success", "failed", "failed", "skipped", "failed", "failed", "failed", "running"])
    out = run("run_streaks", conn)
    failed = out[out["status"] == "failed"]
    assert failed["length"].tolist() == [2, 3]
    cur = failed[failed["is_current"] == 1]
    assert len(cur) == 1 and int(cur["length"].iloc[0]) == 3
    assert "3 lần chạy gần nhất đều lỗi" in health_warnings(conn, today=TODAY)[0]       # cùng kết luận với cảnh báo đang dùng


def test_run_streaks_no_current_failure(conn):
    _runs(conn, ["failed", "failed", "success"])
    out = run("run_streaks", conn)
    assert out[out["status"] == "failed"]["is_current"].tolist() == [0]
    assert health_warnings(conn, today=TODAY) == []
