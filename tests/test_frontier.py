import numpy as np
import pandas as pd
import pytest

from src.paper.engine import Book
from src.research.frontier import paths, trading_stats
from src.research.holding import ExitPolicy, edge_table, target_age
from src.research.regimes import fit_hmm, regimes
from src.research.signals import factors, meta_labels


def existing(age=10):
    b = Book("demo", 2_000_000, 1, 10)
    b.positions["A"] = {"entry_session": 1}
    b.session = age
    return b


@pytest.mark.parametrize("h", [5, 10, 20, 40])
def test_exit_age_counts_open_to_open(h):
    pol = ExitPolicy("fixed" + str(h), 1, {})
    b = existing(h - 1)
    pol.decide(b, "d", ["B", "C", "A"], True, True)
    assert not b.to_sell
    b.session = h
    assert pol.decide(b, "e", ["A", "B", "C"], True, False)
    assert b.to_sell == ["A"] and b.to_buy == ["B", "C"]


def test_active_overlay_and_pending_exit():
    p = ExitPolicy("adaptive", 1, {})
    b = existing(3)
    p.decide(b, "d", ["A", "B"], False, False)
    assert b.to_sell == ["A"] and b.to_buy == []
    p.decide(b, "e", ["A", "B"], True, True)
    assert b.to_sell == ["A"] and b.to_buy == ["B"]


def test_adaptive_limits():
    assert [target_age(x, 5) for x in (1, 5, 6, 10, 11)] == [40, 40, 20, 20, 10]
    b = existing(10)
    p = ExitPolicy("adaptive", 1, {})
    p.decide(b, "a", ["B", "A"], True, True)
    assert not b.to_sell
    p.decide(b, "b", ["B", "C", "A"], True, False)
    assert b.to_sell == ["A"]


def test_hurdle_changes_with_costs():
    for extra, retain in [(0, False), (20, True)]:
        b = existing()
        policy = ExitPolicy("cost", 1, {"d": [0.009, 0.005, 0.0, 0.0, 0.0]}, extra)
        assert policy.threshold == pytest.approx(0.006 + 2 * extra / 10000)
        policy.decide(b, "d", ["B", "C", "A"], True, True)
        assert (not b.to_sell) == retain and policy.evaluated == 1
    b = existing(40)
    ExitPolicy("adaptive_cost", 1, {"d": [0.0] * 5}).decide(b, "d", ["A", "B"], True, True)
    assert b.to_sell == ["A"]


def test_edge_uses_mature_outcomes():
    days = pd.bdate_range("2021-01-01", periods=120)
    d = pd.DataFrame(dict(date=days.repeat(10), score=np.tile(np.arange(10), 120), ret_fwd_10=0.1))
    out = edge_table(d, "score", 1, days)
    d.loc[d.date > days[-12], "ret_fwd_10"] = 10
    pd.testing.assert_frame_equal(out, edge_table(d, "score", 1, days))
    assert out.iloc[:73].isna().all().all() and out.iloc[73].notna().all()


def test_factors_causal_with_missing_day_and_flat_bar():
    dates = pd.bdate_range("2021-02-01", periods=60)
    b = pd.DataFrame(dict(date=dates, symbol="X", open=10, high=10, low=10, close=10, volume=1))
    b.loc[2, "volume"] = 0
    before = factors(b)
    b.loc[45:, "high"] = 20
    after = factors(b)
    assert before.close_location.iloc[-1] == 0.5 and before.downside.iloc[-1] == 0
    pd.testing.assert_frame_equal(before.iloc[:44], after.iloc[:44])


def test_meta_no_immature_or_future_labels():
    dates = pd.bdate_range("2021-01-01", periods=260)
    ids = np.tile(np.arange(20), len(dates))
    d = pd.DataFrame(
        dict(
            date=dates.repeat(20),
            symbol=ids,
            ridge=ids,
            lightgbm=ids,
            lambdarank=-ids,
            ret_5=ids,
            avg_value20=ids,
            volatility20=ids,
            volume_ratio20=ids,
            ret_fwd_20=np.random.default_rng(1).normal(0, 0.1, len(ids)),
            breadth_ma20=0.55,
        )
    )
    before, folds = meta_labels(d, "ridge", dates)
    assert (folds.last_exit <= folds.start).all() and before.prob.between(0, 1).all()
    d.loc[d.date > dates[190], "ret_fwd_20"] = -0.5
    after, _ = meta_labels(d, "ridge", dates)
    pd.testing.assert_series_equal(before.prob[before.date <= dates[211]], after.prob[after.date <= dates[211]])


def test_hmm_prefix_matches_and_filters_stress():
    rng = np.random.default_rng(2)
    dates = pd.bdate_range("2020-01-01", periods=230)
    r = np.r_[rng.normal(0, 0.006, 195), np.tile([0.06, -0.06], 18)[:35]]
    px = pd.Series(np.cumprod(1 + r), index=dates)
    all_days = regimes(px, dates[130], window=120, refit=30)
    first = regimes(px.iloc[:190], dates[130], window=120, refit=30)
    pd.testing.assert_frame_equal(first, all_days.iloc[:60])
    assert (all_days.trained < all_days.index).all() and all_days.high.between(0, 1).all()
    assert not all_days.allow.iloc[-1]
    with pytest.raises(ValueError):
        fit_hmm(np.zeros(5))


def test_resampling_counts_first_loss_and_repeats():
    r, d = paths(np.full(100, -0.01), 20, reps=15, horizon=5)
    assert np.allclose(d, 1 - 0.99**5) and np.allclose(-r, d)
    x = np.arange(100) * 0.001
    assert np.array_equal(paths(x, 10, 25)[0], paths(x, 10, 25)[0])
    with pytest.raises(ValueError):
        paths(x, 101)


def test_annualized_fee_rate():
    dates = pd.date_range("2024-10-01", periods=251)
    market = pd.DataFrame(index=dates)
    j = [{"nav": 1000.0}] * 251
    t = [dict(side="sell", fees=2.0, value=800.0, date="2024-10-22", entry_date="2024-10-02")]
    s = trading_stats(market, j, t)
    assert s["median_hold"] == 20 and s["cost_rate"] == 0.002 and s["turnover"] == 0.8


def test_restarts_calendar_and_overlap():
    from src.research.restarts import windows

    dates = pd.bdate_range("2021-04-02", periods=1391)
    folds = list(windows(dates))
    assert len(folds) == 19 and all(len(f) == 251 for f in folds)
    assert folds[1][0] == folds[0][63]
    assert folds[-1][-1] == dates[1384]
    assert not list(windows(dates[:250]))


def test_fixed_exit_does_not_override_pending_sell():
    b = existing(8)
    b.to_sell = ["A"]
    ExitPolicy("fixed40", 1, {}).decide(b, "d", ["A", "B"], True, True)
    assert b.to_sell == ["A"] and b.to_buy == ["B"]
