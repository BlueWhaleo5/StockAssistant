from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.paper.engine import Book
from src.paper.independent import decision_hash, verify_seal
from src.research.controls import EXPOSURES, MODELS, residualize, safety, selector
from src.research.execution import Rule, replay
from src.research.relative import align_index, attribution
from src.research.robustness import settings
from src.research.small_capital import LotPlanner


def quote(close=10.0):
    return SimpleNamespace(
        open=close, close=close, reference=close, volume=500000, open_capacity=5000, bid_cap=-1, ask_cap=-1
    )


@pytest.mark.parametrize("funds,count", [(616550, 0), (626550, 100)])
def test_cts_boundary(funds, count):
    b = Book("a", funds, 1, 10)
    b.to_buy = ["CTS"]
    plan = LotPlanner("fit").plan(b, {"CTS": quote(5.83)}, Rule(), settings(1)["costs"], 1)
    assert plan.get("CTS", 0) == count


def test_reserves_and_ranking():
    b = Book("a", 2_000_000, 1, 10)
    b.to_buy = ["A", "B"]
    d = {"A": quote(10.0), "B": quote(18.0)}
    args = (b, d, Rule(), settings(1)["costs"], 1)
    assert LotPlanner("wide").plan(*args) == {"A": 100}
    assert LotPlanner("fit").plan(*args) == {"B": 100}
    assert LotPlanner("unit").plan(*args) == {"A": 186}
    b.cash = 0
    b.receivables = [(2, 2_000_000)]
    assert not LotPlanner("fit").plan(*args)
    b.session = 1
    assert LotPlanner("fit").plan(*args) == {"B": 100}


def test_multislot_no_overspend():
    rng = np.random.default_rng(40)
    for _ in range(50):
        b = Book("b", 10_000_000, 5, 10)
        b.cash = rng.uniform(1.0e6, 10.0e6)
        d = {str(i): quote(px) for i, px in enumerate(rng.uniform(2, 35, 15))}
        b.to_buy = list(d)
        orders = LotPlanner("fit").plan(b, d, Rule(extra_bps=20), settings(5)["costs"], 1)
        assert len(orders) <= 5 and all(q % 100 == 0 for q in orders.values())
        assert sum(d[s].close * n * 1000 * 1.07 * 1.0045 for s, n in orders.items()) <= b.cash + 0.001


def test_invalid_capital():
    with pytest.raises(ValueError):
        replay(1, Rule(), None, None, None, initial=-1)
    with pytest.raises(ValueError):
        replay(1, Rule(committed=False), None, None, None, allocator=LotPlanner("wide"))


def test_attribution_timing_and_fees():
    days = pd.date_range("2025-01-01", periods=3)
    index = pd.DataFrame({"open": [10.0, 10.0, 11.0], "close": [10.0, 11.0, 12.0]}, index=days)
    # One share, held through both intraday returns, with a 10 VND fee.
    j = [dict(date=str(d.date()), nav=v) for d, v in zip(days, [10010.0, 11000.0, 12000.0])]
    t = [dict(symbol="A", side="buy", date=j[1]["date"], shares=1, fees=10.0)]
    q = {d: {"A": SimpleNamespace(open=v.open, close=v.close)} for d, v in index.iterrows()}
    att = attribution(j, t, q, index)
    assert abs(att.selection.sum()) < 1e-12 and att.cost.sum() < 0
    assert att.exposure.tolist() == [0.0, 1.0]
    assert att[["selection", "allocation", "cost"]].sum().sum() == pytest.approx(12000 / 10010 - 1.2)


def test_index_alignment_rejects_missing_and_revised():
    dates = pd.date_range("2020-01-01", periods=2)
    b = pd.DataFrame({"date": dates, "vn30": [100.0, 102.0]})
    m = pd.DataFrame({"date": dates, "open": [99.0, 101.0], "close": [100.0, 102.0]})
    assert len(align_index(m, b)) == 2
    for bad in [m.head(1), m.assign(close=101.0), pd.concat([m, m])]:
        with pytest.raises(ValueError):
            align_index(bad, b)


def test_orthogonality_and_missing():
    rng = np.random.default_rng(40)
    d = pd.DataFrame({n: rng.normal(size=200) for n in EXPOSURES + MODELS[:2]})
    d["date"] = pd.date_range("2021-02-02", periods=4).repeat(50)
    d.loc[:50, "beta"] = np.nan
    p, c = residualize(d)
    assert c.max_dot.max() < 1.0e-9 and p.neutral_ridge.notna().all()


def test_switch_only_when_label_matured():
    cal = pd.bdate_range("2020-01-01", periods=390)
    s = np.tile(np.arange(30), len(cal))
    d = pd.DataFrame(
        dict(date=cal.repeat(30), ridge=-s, neutral_ridge=-s, ensemble=s, beat=-s, relative=-s, excess60=s / 500)
    )
    pred, folds = selector(d, cal, "ridge")
    assert folds.iloc[0].selected == "ridge" and folds.iloc[-1].selected == "ensemble"
    d.loc[d.date > cal[-62], "excess60"] = -1.0
    second, f2 = selector(d, cal, "ridge")
    assert np.array_equal(pred, second)
    pd.testing.assert_frame_equal(folds, f2)


def test_crash_causality():
    days = pd.bdate_range("2021-01-04", periods=180)
    idx = pd.DataFrame({"close": np.r_[np.full(80, 100), np.full(100, 90)]}, index=days)
    signal = safety(idx)
    assert not signal.paused.iloc[79] and signal.paused.iloc[80] and not signal.paused.iloc[-1]
    pd.testing.assert_frame_equal(signal.iloc[:90], safety(idx.iloc[:90]))


def test_decision_hash_excludes_future_labels():
    date = pd.to_datetime(["2026-12-29", "2026-12-30"])
    p = pd.DataFrame(dict(date=date, symbol="A", ret_fwd_60=np.nan, ridge=0.7))
    bars = p[["date", "symbol"]].assign(
        open=12.0, close=12.0, reference=12.0, volume=10000, open_capacity=100, vn30=1300.0, vnindex=1230.0
    )
    digest = decision_hash(bars, p)
    p.ret_fwd_60 = 0.2
    p.loc[1, "ridge"] = 0.9
    assert decision_hash(bars, p) == digest
    p.loc[0, "ridge"] = 0.8
    assert decision_hash(bars, p) != digest


def test_seal_rejects_mutation(tmp_path):
    (tmp_path / "seal.json").write_text("{}")
    with pytest.raises(ValueError):
        verify_seal(tmp_path, "changed")
