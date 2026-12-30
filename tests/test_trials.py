import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.paper.engine import Book
from src.paper.registry import publish
from src.research.attribution import attribution
from src.research.calibrate import METHODS, calibrate, evaluate, transform
from src.research.execution import Rule, offer, plan, replay, tape
from src.research.robustness import settings


def bar(**kw):
    return SimpleNamespace(
        **(
            dict(
                open=10.0,
                close=10.0,
                reference=10.0,
                volume=10000.0,
                open_capacity=200,
                prev_med=20000.0,
                bid_cap=-1,
                ask_cap=-1,
            )
            | kw
        )
    )


def test_fixed_quantity_settlement_and_buffer():
    book = Book("trial", 2_000_000, 1, 10)
    book.to_buy = ["A", "B"]
    day = {"A": bar(), "B": bar(close=3)}
    assert plan(book, day, Rule(), settings(1)["costs"], 1) == {"A": 100}
    book.cash = 0
    book.receivables = [(2, 2_000_000)]
    assert not plan(book, day, Rule(), settings(1)["costs"], 1)
    book.session = 1
    assert plan(book, day, Rule(), settings(1)["costs"], 1) == {"A": 100}


@pytest.mark.parametrize(
    "row,side,reason",
    [
        (None, "buy", "missing"),
        (bar(volume=0), "sell", "no_trade"),
        (bar(open=10.7), "buy", "limit_proxy"),
        (bar(open=9.3), "sell", "limit_proxy"),
        (bar(open_capacity=99), "buy", "below_lot"),
    ],
)
def test_blocked(row, side, reason):
    assert offer(row, side, 200, Rule()) == (None, reason)


def test_side_caps_and_partial():
    q = bar(bid_cap=110, ask_cap=300)
    assert offer(q, "buy", 200, Rule())[0].buy_capacity == 100
    assert offer(q, "sell", 200, Rule())[0].sell_capacity == 200


def test_no_same_open_fallback():
    dates = pd.date_range("2025-01-02", periods=3)
    market = pd.DataFrame(dict(active=True, vol=0.2), index=dates)
    quotes = {d: {"A": bar(), "B": bar()} for d in dates}
    quotes[dates[1]]["A"] = bar(open=10.7)
    ranks = {d: ["A", "B"] for d in dates}
    _, _, j, tx, orders, _ = replay(1, Rule(), market, quotes, ranks)
    assert not tx and orders[0]["reason"] == "limit_proxy"
    assert json.loads(j[0]["buy_plan"]) == {"A": 100}
    assert replay(1, Rule(committed=False), market, quotes, ranks)[3][0]["symbol"] == "B"


def test_auction_file_rejects_partial_or_mismatched(tmp_path):
    dates = pd.date_range("2026-01-01", periods=2)
    bars = pd.DataFrame(
        dict(
            date=dates,
            symbol="A",
            open=10.0,
            close=10.0,
            reference=10.0,
            volume=200,
            open_capacity=100,
            vnindex=100,
            vn30=90,
            split=1,
            dividend=0,
        )
    )
    a = bars[["date", "symbol"]].assign(price=10.0, bid_cap=100, ask_cap=100)
    path = tmp_path / "auction.parquet"
    for bad in [a.head(1), a.assign(price=9.0), a.assign(bid_cap=300), a.assign(ask_cap=-1)]:
        bad.to_parquet(path)
        with pytest.raises(ValueError):
            tape(bars, dates[0], path)
    a.to_parquet(path)
    assert tape(bars, dates[0], path)[1][dates[0]]["A"].bid_cap == 100


def test_attribution_partial_and_open_positions():
    b = Book("s", 2_000_000, 1, 10)
    b.cash = 1_050_000
    b.positions["A"] = {"shares": 100, "last_price": 11.0}
    fills = [
        dict(symbol="A", side="buy", value=2_000_000, fees=10000),
        dict(symbol="A", side="sell", value=1_070_000, fees=10000),
    ]
    assert attribution(fills, b).iloc[0].pnl == 150000
    with pytest.raises(ValueError):
        attribution(fills[:-1], b)


def test_calibration_numerics():
    x = np.linspace(0, 1, 100)
    for y in [(x > 0.5).astype(int), np.ones(100)]:
        est = transform(x, y, x)
        for result in est.values():
            assert np.isfinite(result).all() and (result >= 0).all() and (result <= 1).all()
        assert (np.diff(est["beta"]) >= -1e-7).all()


def test_calibration_causality_and_cohort():
    dates = pd.bdate_range("2021-01-04", periods=450)
    s = np.tile(np.arange(20), len(dates))
    rng = np.random.default_rng(42)
    p = pd.DataFrame(
        dict(
            date=dates.repeat(20),
            symbol=s.astype(str),
            ridge=s,
            lightgbm=s,
            lambdarank=-s,
            ret_fwd_60=rng.normal(0, 0.04, len(s)),
        )
    )
    d, f = calibrate(p, "ridge", dates)
    p.loc[p.date > dates[-62], "ret_fwd_60"] = np.nan
    other, _ = calibrate(p, "ridge", dates)
    pd.testing.assert_frame_equal(d[METHODS], other[METHODS])
    assert (f.matured <= f.start).all() and (f.train_dates >= 126).all()
    stats, bins, tests = evaluate(other)
    assert stats.n.nunique() == 1 and stats.n.iloc[0] == other.hit.notna().sum()
    assert bins.groupby("method").n.sum().nunique() == 1 and set(tests.block) == {20, 60}


def test_risk_response_uses_previous_close():
    dates = pd.bdate_range("2026-01-05", periods=10)
    m = pd.DataFrame(dict(active=True, vol=0.30), index=dates)
    q = {d: {"A": bar(close=10 if i < 4 else 7.0)} for i, d in enumerate(dates)}
    ranks = {d: ["A"] for d in dates}
    _, _, j, t, _, _ = replay(1, Rule(risk="stop"), m, q, ranks)
    assert j[4]["cooldown"] == 20 and t[-1]["side"] == "sell" and t[-1]["date"] == str(dates[5].date())
    assert replay(1, Rule(risk="vol"), m, q, ranks)[2][0]["scale"] == 0.5


def test_registry_append_and_revision_guard(tmp_path):
    dates = pd.date_range("2026-01-01", periods=3)
    d = pd.DataFrame(dict(date=dates, symbol="A", score=[1, 2, 3]))

    def save(n, version=1):
        return publish(tmp_path, dict(version=version), [d], {"data": d.iloc[:n]}, dict(end=str(dates[n - 1].date())))

    first = save(1)
    assert first == save(1)
    second = save(2)
    assert json.loads((second / "manifest.json").read_text())["previous_manifest"]
    with pytest.raises(ValueError):
        save(1)
    d.loc[0, "score"] = 10
    with pytest.raises(ValueError):
        save(3)
    assert save(3, version=2).parent != first.parent
    d.loc[0, "score"] = 1
    (second / "data.csv").write_text("changed")
    with pytest.raises(ValueError):
        save(3)


def test_rank_control_keeps_pool_and_repeats():
    from scripts.rank_control import scramble

    ranks = {1: list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")}
    a = scramble(ranks, "top15", np.random.default_rng(42))
    assert a == scramble(ranks, "top15", np.random.default_rng(42))
    assert sorted(a[1]) == ranks[1] and a[1][15:] == ranks[1][15:]
    assert a[1][:15] != ranks[1][:15]
