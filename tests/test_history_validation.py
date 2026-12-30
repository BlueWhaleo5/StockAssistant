import json

import numpy as np
import pandas as pd

from src.research import history
from src.research.validation import regimes, replay


def test_membership_no_future_quarter(monkeypatch):
    quarters = pd.period_range("2020Q1", periods=5, freq="Q")
    df = pd.DataFrame({"date": quarters.start_time})
    labels = pd.Series([None, "HOSE", None, "OTHER", "HOSE"], index=quarters)
    monkeypatch.setattr(history, "quarter_labels", lambda x: labels)
    assert history.prior_hose(df).tolist() == [False, False, True, True, False]
    labels.iloc[3:] = "HOSE"
    assert history.prior_hose(df).tolist()[:4] == [False, False, True, True]


def test_flow_available_next_traded_day(tmp_path):
    dates = pd.bdate_range("2022-01-03", periods=5)
    bars = pd.DataFrame(dict(symbol="AAA", date=dates, volume=1))
    (tmp_path / "flows").mkdir()
    keys = "f_buy f_sell value mcap f_own_pct f_room f_room_total deal_value buy_orders sell_orders buy_unmatched sell_unmatched".split()
    flow = pd.DataFrame({c: np.ones(5) for c in keys})
    flow["date"] = dates
    flow.to_parquet(tmp_path / "flows" / "AAA.parquet")
    frame = history.enrich(bars, bars, tmp_path)
    assert frame.order_imb_5.isna().all()


def test_regime_lag():
    x = pd.Series([100] * 199 + [102, 99, 100])
    states = regimes(x)
    assert states.iloc[:200].isna().all()
    assert states.iloc[200:].tolist() == ["above", "below"]


def test_validation_replay(tmp_path):
    from src.research.lab_data import demo, prepare

    f, bars, _ = prepare(demo(), [10], 0)
    p = f.loc[f.date >= f.date.unique()[-50], ["date", "symbol", "ret_fwd_10"]].copy()
    p["lightgbm"] = np.arange(len(p)) % 9
    old = p[["date", "symbol"]].assign(legacy=p.lightgbm)
    folder = tmp_path / "results"
    replay(f, bars, {10: (p, [])}, old, folder, "2030-01-01")
    report = json.loads((folder / "validation.json").read_text())
    assert report["source"] == "PROXY"
    nav = pd.read_csv(folder / "nav.csv", index_col=0)
    assert np.allclose(nav.iloc[0], 1)
    assert nav.lightgbm_h10_k1.equals(nav.legacy_h10_k1)
    assert len(pd.read_csv(folder / "metrics.csv")) == 6
