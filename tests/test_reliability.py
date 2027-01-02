from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.paper.diagnostics import queues
from src.paper.engine import Book, Quote
from src.paper.forward import lineage
from src.paper.shadow import ShadowPool, opening_quote, risk_budget
from src.research.adaptive import drift, dynamic_weights
from src.research.confidence import GAP, MODELS, calibration, confidence


def sample():
    dates = pd.bdate_range("2020-01-01", periods=200)
    x = np.arange(20)
    s = np.tile(x, len(dates))
    table = pd.DataFrame(
        dict(date=dates.repeat(len(x)), symbol=s.astype(str), ridge=s, lightgbm=s, lambdarank=-s, ret_fwd_60=s * 0.01)
    )
    return dates, table


def test_probability_maturity_and_votes():
    dates, table = sample()
    d = confidence(table, "ridge", dates)
    assert not d.loc[d.date < dates[GAP + 59], "accept"].any()
    assert d[d.accept].symbol.unique().tolist() == ["19", "18"]
    assert d.loc[d.accept, "prob"].min() == pytest.approx(1)
    assert calibration(d).iloc[1].known == 160


def test_tail_not_counted_as_a_loss():
    dates, table = sample()
    table.loc[table.date >= dates[-61], "ret_fwd_60"] = np.nan
    result = calibration(confidence(table, "ridge", dates))
    assert result.iloc[0].known == (len(dates) - 61) * 15


def test_future_labels_do_not_influence_decisions():
    dates, a = sample()
    market = pd.DataFrame({"vn30": np.arange(len(dates)) + 100}, index=dates)
    b = a.copy()
    b.loc[b.date > dates[-1 - GAP], "ret_fwd_60"] *= -1
    for func in [
        lambda t: confidence(t, "ridge", dates).drop(columns=["hit", "net"]),
        lambda t: dynamic_weights(t, market),
        lambda t: drift(t, "ridge", dates),
    ]:
        pd.testing.assert_frame_equal(func(a), func(b))
    weights = dynamic_weights(a, market)
    assert np.allclose(weights[MODELS].sum(axis=1), 1)
    assert weights.iloc[-1].ridge > weights.iloc[-1].lambdarank


def test_psi_and_quality():
    dates, a = sample()
    a.loc[a.date >= dates[126], "ridge"] += 500
    a.ret_fwd_60 *= -1
    flags = drift(a, "ridge", dates)
    assert flags.iloc[:126].psi.isna().all()
    assert flags.iloc[-1].distribution_alert and flags.iloc[-1].quality_alert


@pytest.mark.parametrize("rate", [-0.001, float("nan"), 1])
def test_bad_slip(rate):
    with pytest.raises(ValueError):
        Quote(10, None, None, 100, 10, extra_slippage=rate)


def bar():
    return SimpleNamespace(open=10, close=10, reference=10, open_capacity=1500, lag_vol=0.02)


def test_capacity_and_slip():
    book = Book("s", 5_000_000, 1, 10)
    book.to_buy = ["A"]
    q = opening_quote(bar(), book, "A", True)
    assert q.volume == 100 and q.extra_slippage > 0.0005
    tx = book.fill("2026-01-05", {"A": q}, {"fee_per_side": 0, "sell_tax": 0, "min_hold_days": 0})
    assert tx[0]["shares"] == 100
    assert tx[0]["fees"] == pytest.approx(q.extra_slippage * 1_000_000)
    assert book.cash >= 0


def test_allocation_limits():
    book = Book("s", 10_000_000, 5, 10)
    book.to_buy = list("ABCDE")
    data = pd.DataFrame(np.random.default_rng(22).normal(0, 0.07, (60, 5)), columns=book.to_buy)
    budget = risk_budget(book, book.cash, data)
    assert 0 < sum(budget.values()) < book.cash
    assert max(budget.values()) <= 0.35 * book.cash
    assert risk_budget(book, book.cash, data.iloc[:5])["A"] == book.cash / 5


def test_atomic_shadow_resume(tmp_path):
    file = tmp_path / "paper.sqlite"
    pool = ShadowPool(file, "v1")
    ranks = {p.score: ["A"] for _, p in pool.rules.values()}
    allowed = {(p.score, p.gate): set() for _, p in pool.rules.values()}
    args = ({"A": bar()}, ranks, allowed, True, pd.DataFrame())
    with pytest.raises(KeyError):
        pool.advance("2026-01-05", None, args[0], ranks, {}, True, args[-1])
    assert pool.last is None and pool.books["baseline_k1"].last_date is None
    pool.advance("2026-01-05", None, *args)
    pool.close()
    with pytest.raises(ValueError):
        ShadowPool(file, "v2")
    pool = ShadowPool(file, "v1")
    with pytest.raises(ValueError):
        pool.advance("2026-01-07", None, *args)
    pool.advance("2026-01-06", "2026-01-05", *args)
    pool.advance("2026-01-06", "2026-01-05", *args)
    log, tx = pool.export()
    assert len(log) == 48 and log.groupby("strategy").size().eq(2).all()
    assert "baseline_k1" in set(tx.strategy) and "confidence_k1" not in set(tx.strategy)
    pool.advance("2026-01-07", "2026-01-06", args[0], ranks, allowed, False, args[-1])
    pool.close()
    assert queues(tmp_path).still_pending.all() and len(queues(tmp_path)) > 0


def test_lineage_rejects_revised_scores():
    dates, a = sample()
    frame = a[["date", "symbol"]].assign(ret_1=0.0)

    def key():
        return lineage(frame, frame, a, {}, dates[-2])

    prev = key()
    a.ret_fwd_60 = 0.0
    a.loc[a.date == dates[-1], "ridge"] = 0
    assert key() == prev
    a.loc[0, "ridge"] = 100
    assert key() != prev


def test_one_lot_relaxes_only_exits():
    from src.research.lab import simulate
    from src.research.robustness import settings

    dates = pd.bdate_range("2020-01-01", periods=215)
    market = pd.DataFrame({"vn30": np.arange(len(dates)) + 100.0}, index=dates)
    d = dates[-15:]
    pred = pd.DataFrame({"date": d, "symbol": ["A"] * 10 + ["B"] * 5, "ret_fwd_60": 0.0, "ridge": 1.0})

    def replay(cap, relax):
        quotes = {}
        for i, date in enumerate(d):
            row = SimpleNamespace(
                open=10, close=10, reference=10, open_capacity=cap if i < 10 else 50, dividend=0, split=1
            )
            quotes[date] = {"A": row, "B": row}
        return [
            x["side"] for x in simulate(pred, "ridge", 60, settings(1), market, quotes, None, one_lot_exit=relax)[2]
        ]

    assert replay(50, True) == []
    assert replay(100, False) == ["buy"]
    assert replay(100, True) == ["buy", "sell"]
