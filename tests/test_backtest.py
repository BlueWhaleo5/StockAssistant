import json

import numpy as np
import pandas as pd
import pytest

from src.backtest.run import ma_cross_signals, metrics, simulate

COSTS = {"fee_per_side": 0.0015, "sell_tax": 0.001, "min_hold_days": 2}
NO_COSTS = {"fee_per_side": 0.0, "sell_tax": 0.0, "min_hold_days": 0}


def _prices(opens, closes):
    dates = pd.bdate_range("2026-01-05", periods=len(opens))
    return pd.DataFrame({"date": dates, "open": opens, "close": closes})


def _signals(prices, values):
    return pd.Series(values, index=pd.DatetimeIndex(prices["date"]))


def test_enters_next_open_and_charges_costs():
    p = _prices([10, 11, 12, 13, 14], [10.5, 11.5, 12.5, 13.5, 14.5])
    equity, trades = simulate(p, _signals(p, [1, 0, 0, 0, 0]), COSTS)
    t = trades.iloc[0]
    assert t["entry_date"] == p["date"][1] and t["entry_price"] == 11
    # Tín hiệu tắt từ ngày 0 nhưng T+2: chỉ bán được ở phiên thứ 2 sau ngày mua (giá mở cửa 13).
    assert t["exit_date"] == p["date"][3] and t["exit_price"] == 13
    expected = (1 - 0.0015) * 13 / 11 * (1 - 0.0025) - 1
    assert t["net_return"] == pytest.approx(expected)
    assert equity.iloc[-1] == pytest.approx(1 + expected)
    assert equity.iloc[0] == 1.0


def test_buy_hold_closes_at_last_close():
    p = _prices([10, 10, 12], [10, 11, 15])
    equity, trades = simulate(p, _signals(p, [1, 1, 1]), COSTS)
    assert len(trades) == 1
    assert trades.iloc[0]["exit_price"] == 15
    assert equity.iloc[-1] == pytest.approx((1 - 0.0015) * 15 / 10 * (1 - 0.0025))


def test_no_signal_no_trades():
    p = _prices([10, 11, 12], [10, 11, 12])
    equity, trades = simulate(p, _signals(p, [0, 0, 0]), COSTS)
    assert trades.empty and (equity == 1.0).all()
    assert metrics(equity, trades)["n_trades"] == 0


def test_reenters_after_exit():
    p = _prices([10] * 6, [10] * 6)
    _, trades = simulate(p, _signals(p, [1, 0, 1, 0, 0, 0]), NO_COSTS)
    assert len(trades) == 2
    assert trades["net_return"].tolist() == [0.0, 0.0]


def test_metrics_known_curve():
    equity = pd.Series([1.0, 1.2, 0.9, 1.1], index=pd.date_range("2025-01-01", periods=4, freq="365D"))
    trades = pd.DataFrame({"net_return": [0.2, -0.25, 0.1]})
    m = metrics(equity, trades)
    assert m["total_return"] == pytest.approx(0.1)
    assert m["max_drawdown"] == pytest.approx(0.25)
    assert m["win_rate"] == pytest.approx(2 / 3)
    assert m["n_trades"] == 3
    assert m["cagr"] == pytest.approx(1.1 ** (1 / (1095 / 365.25)) - 1)


def test_ma_cross_uses_only_past():
    p = _prices([1.0] * 60, list(range(1, 61)))
    sig = ma_cross_signals(p)
    assert (sig.iloc[:49] == 0).all()     # chưa đủ 50 phiên cho MA50
    assert (sig.iloc[49:] == 1).all()     # giá tăng đều nên MA20 > MA50


@pytest.mark.parametrize("seed", range(50))
def test_simulate_invariants_random(seed):
    """Với giá và tín hiệu ngẫu nhiên: lệnh không chồng nhau, đúng T+2, vào/ra đúng phiên, equity khớp lệnh."""
    rng = np.random.default_rng(seed)
    n = 80
    closes = 10 * np.exp(np.cumsum(rng.normal(0, 0.03, n)))
    p = _prices(closes * (1 + rng.normal(0, 0.01, n)), closes)
    sig = _signals(p, rng.integers(0, 2, n))
    costs = {**COSTS, "min_hold_days": int(rng.integers(0, 4))}
    equity, trades = simulate(p, sig, costs)

    pos = {d: i for i, d in enumerate(p["date"])}
    entries = [pos[d] for d in trades["entry_date"]]
    exits = [pos[d] for d in trades["exit_date"]]
    assert equity.iloc[-1] == pytest.approx(np.prod(1 + trades["net_return"]))
    assert all(a >= b for a, b in zip(entries[1:], exits[:-1]))
    for k, (i, j) in enumerate(zip(entries, exits)):
        assert sig.iloc[i - 1] == 1
        forced_close = k == len(trades) - 1 and j == n - 1 and trades.iloc[k]["exit_price"] == p["close"].iloc[-1]
        if not forced_close:
            assert sig.iloc[j - 1] == 0 and j - i >= costs["min_hold_days"]
    # Khi đứng ngoài, equity không đổi. Phiên bán vẫn đổi (từ giá đóng cửa hôm trước sang giá mở cửa).
    held = np.zeros(n, dtype=bool)
    for i, j in zip(entries, exits):
        held[i:j + 1] = True
    flat = ~held
    flat[0] = False
    assert np.allclose(equity.to_numpy()[1:][flat[1:]], equity.to_numpy()[:-1][flat[1:]])


def test_signals_missing_dates_and_nan_are_flat():
    p = _prices([10] * 5, [10] * 5)
    sig = pd.Series([1.0, np.nan], index=[p["date"][2], p["date"][3]])
    _, trades = simulate(p, sig, NO_COSTS)
    assert len(trades) == 1 and trades.iloc[0]["entry_date"] == p["date"][3]


def test_main_writes_baseline(tmp_path, monkeypatch):
    from src.backtest import run

    (tmp_path / "raw").mkdir()
    (tmp_path / "reports").mkdir()
    rng = np.random.default_rng(0)
    for sym in ["FPT", "VNINDEX"]:
        closes = 10 * np.exp(np.cumsum(rng.normal(0, 0.02, 300)))
        _prices(closes, closes).to_parquet(tmp_path / "raw" / f"{sym}.parquet", index=False)
    settings = {"market": {"symbols": ["FPT"], "index": "VNINDEX"}, "costs": COSTS}
    monkeypatch.setattr(run, "get_settings", lambda: settings)
    monkeypatch.setattr(run, "get_path", lambda key: tmp_path / key)
    monkeypatch.setattr("sys.argv", ["run"])

    run.main()
    report = json.loads((tmp_path / "reports" / "baseline.json").read_text(encoding="utf-8"))
    assert set(report["results"]["FPT"]) == {"buy_hold", "ma_cross"}
    assert set(report["results"]["VNINDEX"]) == {"buy_hold"}
    assert report["costs"] == COSTS

    monkeypatch.setattr("sys.argv", ["run", "--strategy", "model"])
    with pytest.raises(SystemExit, match="Giai đoạn 3"):
        run.main()
