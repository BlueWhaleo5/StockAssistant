"""Báo cáo tuần: xác định tuần đã khép lại, PSI, độ lệch dữ liệu, bảng danh mục."""
import sqlite3

import numpy as np
import pandas as pd

from src.paper import weekly
from src.storage.db import SCHEMA


def test_week_label():
    assert weekly.week_of("2026-11-02") == "2026-W45"
    assert weekly.week_of("2026-11-09") == "2026-W46"
    assert weekly.week_of("2027-01-01") == "2026-W53"                       # tuần ISO, không phải năm dương lịch


def test_complete_weeks():
    w45 = [f"2026-11-0{d}" for d in range(2, 7)]                            # thứ Hai → thứ Sáu
    assert weekly.complete_weeks(w45) == ["2026-W45"]
    assert weekly.complete_weeks(w45[:4]) == []                             # mới đến thứ Năm
    assert weekly.complete_weeks(w45[:4] + ["2026-11-09"]) == ["2026-W45"]  # thứ Sáu nghỉ lễ, đã sang tuần sau
    assert weekly.complete_weeks(w45 + ["2026-11-09", "2026-11-10"]) == ["2026-W45"]


def test_psi_detects_shift():
    rng = np.random.default_rng(0)
    base = rng.normal(0, 1, 50_000)
    assert weekly.psi(base, rng.normal(0, 1, 2_000)) < 0.02
    assert weekly.psi(base, rng.normal(1, 1, 2_000)) > weekly.PSI_ALERT
    assert np.isnan(weekly.psi(base, rng.normal(0, 1, 5)))                 # quá ít mẫu
    many_zeros = np.r_[np.zeros(40_000), rng.random(10_000)]               # nhiều giá trị trùng: ngưỡng gộp lại
    assert weekly.psi(many_zeros, many_zeros[::20]) < 0.02


def test_drift_stock_and_market_level():
    rng = np.random.default_rng(1)
    dates = pd.bdate_range("2024-01-01", periods=300)
    rows = []
    for i, d in enumerate(dates):
        recent = i >= 295
        breadth = 0.99 if recent else rng.random() * 0.9                    # cấp thị trường: cao bất thường
        for s in range(60):
            rows.append({"date": d, "symbol": f"S{s}", "steady": rng.normal(),
                         "shifted": rng.normal(2 if recent else 0), "breadth": breadth,
                         "gappy": np.nan if recent and s < 20 else rng.normal()})
    data = pd.DataFrame(rows)
    out = weekly.drift(data, dates[294], dates[295:], train_years=2, cols=["steady", "shifted", "breadth", "gappy"])
    assert out["psi"]["shifted"] > weekly.PSI_ALERT and out["psi"]["steady"] < weekly.PSI_WARN
    assert list(weekly.unusual(out).index) == ["shifted"]
    assert "breadth" not in out["psi"] and out["market"]["breadth"] > 0.98
    assert set(out["missing"]) == {"gappy"}
    assert out["coverage"] == (60, 60)


def test_drift_ignores_slow_features_that_always_wander():
    """Đặc trưng trôi theo thị trường (mọi mã cùng dịch) có PSI lớn ở mọi tuần: không coi là bất thường."""
    rng = np.random.default_rng(2)
    dates = pd.bdate_range("2023-01-02", periods=500)
    level = 2 * np.sin(2 * np.pi * np.arange(len(dates)) / 120)            # mức chung trôi chậm, lên xuống theo chu kỳ
    rows = [{"date": d, "symbol": f"S{s}", "slow": level[i] + rng.normal(0, 0.3)}
            for i, d in enumerate(dates) for s in range(40)]
    data = pd.DataFrame(rows)
    out = weekly.drift(data, dates[494], dates[495:], train_years=3, cols=["slow"])
    assert out["psi"]["slow"] > weekly.PSI_ALERT                           # PSI thô lớn...
    assert weekly.unusual(out).empty                                       # ...nhưng đó là mức thường gặp


def test_portfolio_section(monkeypatch):
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    eq = {"model_10": [10.0, 10.2, 10.1, 9.9, 10.3, 10.4, 10.5],
          "etf": [10.0, 10.1, 10.1, 10.2, 10.2, 10.2, 10.3]}
    days = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06", "2026-11-09", "2026-11-10"]
    for name, vals in eq.items():
        for d, v in zip(days, vals):
            conn.execute("INSERT INTO paper_equity VALUES (?, ?, ?, 0, 0, 1)", (name, d, v * 1e6))
    conn.execute("INSERT INTO paper_fills (portfolio, date, symbol, side, shares, price, value, fees, net_return, "
                 "entry_date) VALUES ('model_10', '2026-11-04', 'AAA', 'sell', 100, 20, 2e6, 5000, 0.03, '2026-11-02')")
    s = {"paper": {"start_capital": 10_000_000, "portfolios": {"model_10": {"k": 5}, "etf": {"symbol": "X"}}}}
    lines = weekly.portfolio_section(conn, "2026-W45", s)
    assert lines[0] == "Phiên 02/11 → 06/11 (5 phiên)"
    m = next(line for line in lines if line.startswith("- model_10:"))
    assert "tuần +3.00%" in m and "từ đầu +3.00%" in m and "sụt giảm sâu nhất -2.94%" in m
    assert "1 lệnh" in m and "1/1 lệnh bán có lãi" in m
    lines46 = weekly.portfolio_section(conn, "2026-W46", s)
    m46 = next(line for line in lines46 if line.startswith("- model_10:"))
    assert f"tuần {10.5 / 10.3 - 1:+.2%}" in m46                             # so với cuối tuần trước
    assert lines46[-1] == f"- model_10 so với etf từ đầu: {0.05 - 0.03:+.2%}"
