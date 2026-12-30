import json
import sqlite3
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.data import universe
from src.paper import live
from src.paper.engine import Book, Quote
from src.research.analysis import analyze_factor, hac_mean
from src.research.lab import apply_event, run
from src.research.lab_data import demo, prepare, validate
from src.research.lab_models import allocate, forecast
from src.storage.db import SCHEMA
from src.storage.queries import run as sql

COSTS = dict(fee_per_side=0, sell_tax=0, min_hold_days=3, cash_delay=3, open_slippage=0)
DATES = pd.bdate_range("2024-01-01", periods=30)


def test_paper_cutoff_and_future_cache(tmp_path, monkeypatch):
    data = pd.DataFrame(dict(date=DATES, fwd_ret_3=range(30)))
    path = tmp_path / "model.pkl"
    monkeypatch.setattr(live, "_model_file", lambda: path)
    settings = {
        "paper": {"model_horizon": 3, "model_seeds": [1], "retrain_sessions": 20},
        "validation": {"train_years": 1},
    }
    monkeypatch.setattr(live, "train_latest", lambda hist, *a, **kw: [hist.date.max()])
    assert live.ensure_model(data, settings, DATES[25]) == [DATES[21]]
    assert live.ensure_model(data, settings, DATES[15]) == [DATES[11]]
    assert live.ensure_model(data, settings, DATES[16]) == [DATES[11]]


def test_universe_never_loads_future_status(tmp_path, monkeypatch):
    monkeypatch.setattr(universe, "universe_file", lambda: tmp_path / "universe.parquet")
    pd.DataFrame({"snapshot_date": [DATES[20]]}).to_parquet(universe.universe_file())
    assert universe.as_of(DATES[19]) is None
    folder = tmp_path / "universe_history"
    folder.mkdir()
    pd.DataFrame({"snapshot_date": [DATES[5]]}).to_parquet(folder / f"{DATES[5]:%Y-%m-%d}.parquet")
    assert universe.as_of(DATES[19]).snapshot_date.iloc[0] == DATES[5]


def test_reconstructed_predictions_are_not_live():
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    scores = pd.DataFrame(dict(symbol=list("ABCDEFGHIJK"), score=range(11)))
    live.log_predictions(db, DATES[1], scores, 5, "replay_rank_2024-01-01")
    db.execute("UPDATE predictions SET actual_return=probability")
    assert live.live_ic(db)["days"] == 0 and sql("live_ic", db).empty
    assert len(live.stored_ranking(db, DATES[1])) == 11


def test_open_lock_cannot_be_changed_by_later_low():
    for low in [9.0, 10.7]:
        b = Book("test", 2e6, 1, 10)
        b.decide(["AAA"], True)
        assert not b.fill("d1", {"AAA": Quote(10.7, 10.7, low, 10_000, 10.0)}, COSTS)


def test_partial_execution_cash_and_restart():
    b = Book("test", 2e6, 1, 10)
    b.decide(["AAA"], True)
    q = {"AAA": Quote(10.0, None, None, 10000, 10.0, 200, 100)}
    assert b.fill("d1", q, COSTS)[0]["shares"] == 200
    b.decide([], False)
    assert not b.fill("d2", q, COSTS) and not b.fill("d3", q, COSTS)
    assert b.fill("d4", q, COSTS)[0]["shares"] == 100
    assert b.positions["AAA"]["cost"] == 1e6
    assert b.fill("d5", q, COSTS)[0]["shares"] == 100
    b = Book.from_dict(json.loads(json.dumps(b.to_dict())))
    assert b.cash == 0 and b.equity() == 2e6
    for i in [6, 7, 8]:
        b.fill(str(i), {}, COSTS)
        assert b.cash == (i - 6) * 1e6 and b.equity() == 2e6


def test_split_and_dividend_cash_date():
    b = Book("test", 2e6, 1, 10)
    b.decide(["AAA"], True)
    b.fill("d1", {"AAA": Quote(10, None, None, 200, 10)}, COSTS)
    apply_event(b, "AAA", SimpleNamespace(split=2.0, dividend=500, pay_date=DATES[4]), DATES, 2)
    assert b.positions["AAA"]["shares"] == 400
    assert b.cash == 0 and b.equity() == 2_100_000
    for i in (2, 3, 4):
        b.fill(str(i), {}, COSTS)
        assert b.cash == (100_000 if i == 4 else 0)


def test_direction_frozen_and_purged():
    d = pd.DataFrame({"date": DATES.repeat(12), "symbol": np.tile(np.arange(12), 30), "x": np.tile(np.arange(12), 30)})
    d["fwd_ret_3"] = np.where(d.date < DATES[11], d.x, -d.x)
    a = analyze_factor(d, "x", [3], 0, {"in_sample": (DATES[0], DATES[15]), "out_of_sample": (DATES[15], DATES[-1])})
    assert a["in_sample"]["3"]["n_days"] == 11
    assert a["out_of_sample"]["3"]["direction"] == 1
    assert a["out_of_sample"]["3"]["best_side_excess"] < 0
    assert hac_mean(pd.Series([1.0, 2.0, 3.0]), 0)["hac_t"] == pytest.approx(6 / np.sqrt(2))


def test_optimizer_leaves_cash_when_cost_exceeds_alpha():
    past = pd.DataFrame(np.random.default_rng(13).normal(0, 0.01, (60, 4)))
    w = allocate(past, np.full(4, 0.0001), np.zeros(4), 10, 0.003)
    assert w.sum() < 1e-6
    w = allocate(past, np.array([0.2, 0.1, -0.2, -0.1]), np.zeros(4), 10, 0.003)
    assert w.sum() <= 1.000001 and (w >= 0).all() and w.max() <= 0.500001


def test_reject_duplicate_and_unavailable_fundamentals():
    d = demo().iloc[:100].copy()
    with pytest.raises(ValueError, match="trùng"):
        validate(pd.concat([d, d]))
    d["published"] = d.date
    f, _, _ = prepare(d, [10], 0.0)
    assert f.ep.isna().all()


def test_future_mutation_does_not_change_first_fold():
    d = demo()
    d = d[d.symbol.isin(d.symbol.unique()[:4])].copy()
    f, _, _ = prepare(d, [10], 0.0)
    scores, folds = forecast(f, 10, 1, [1], 2)
    first = pd.Timestamp(folds[0]["test_start"])
    f.loc[f.date >= first, "ret_fwd_10"] *= -1
    next_scores, _ = forecast(f, 10, 1, [1], 2)
    end = pd.Timestamp(folds[0]["test_end"])
    for col in ["ridge", "lightgbm", "lambdarank", "ensemble"]:
        np.testing.assert_allclose(scores.loc[scores.date <= end, col], next_scores.loc[scores.date <= end, col])


def test_demo_end_to_end(tmp_path):
    d = demo()
    d = d[d.date <= d.date.unique()[380]]
    settings = dict(capital=2_000_000, k=1, years=1, seeds=[1], costs=COSTS, min_value=0, rebalance=10, horizons=[10])
    out = tmp_path / "run"
    report = run(d, settings, out, "DEMO")
    assert report["source"] == "DEMO" and len(report["trials"]) == 6
    assert json.loads((out / "report.json").read_text()) == report
    assert pd.read_csv(out / "equity.csv")["VN30"].iloc[0] == 2e6
    assert not pd.read_csv(out / "fills.csv").empty
    with pytest.raises(FileExistsError):
        run(d, settings, out, "DEMO")


def test_cached_adapter_uses_prior_capacity(monkeypatch):
    from src.research import run as legacy
    from src.research.lab_data import cached

    raw = demo().iloc[:100].copy()
    raw.loc[50, "volume"] = 100
    monkeypatch.setattr(
        legacy,
        "load_inputs",
        lambda s: {
            "index": raw[["date", "close"]],
            "target": raw[["date", "close"]],
            "calendar": raw.date,
            "prices": {"SIM00": raw[["date", "open", "high", "low", "close", "volume"]]},
        },
    )
    panel = cached({})
    assert panel.iloc[50].open_capacity == 5000
    with pytest.raises(ValueError, match="Khối lượng"):
        validate(panel)
    assert not prepare(panel, [10], 0, proxy=True)[0].empty


def test_financial_statements_use_later_release():
    from src.data.fundamentals import combine

    inc = pd.DataFrame(
        [dict(year=2024, quarter=1, public_date=pd.Timestamp("2024-04-20"), ni=10.0, gross_profit=20.0, revenue=100.0)]
    )
    bal = pd.DataFrame([dict(year=2024, quarter=1, public_date=pd.Timestamp("2024-05-15"), equity=100.0, assets=300.0)])
    assert combine(inc, bal, pd.Timestamp("2024-05-01")).empty
    assert combine(inc, bal, pd.Timestamp("2024-06-01")).public_date.iloc[0] == pd.Timestamp("2024-05-15")
