import math
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.paper.engine import Book
from src.research.robustness import (
    bootstrap,
    closed_positions,
    locked_split,
    lot_risk,
    pbo,
    protocol,
    regime,
    settings,
)


def test_protocol_and_maturity():
    cfg = protocol()
    dates = pd.bdate_range(end=cfg["train_cutoff"], periods=100)
    dev = pd.DataFrame(dict(date=dates, symbol="AAA", ret_fwd_60=0.11))
    ext = pd.DataFrame(dict(date=pd.bdate_range(cfg["train_cutoff"], periods=8), symbol="AAA", ret_fwd_60=999))
    d, [(train, test)] = locked_split(dev, ext, cfg)
    assert d.loc[train].dropna().date.max() == dates[-62]
    assert d.loc[test].ret_fwd_60.isna().all()
    assert d.loc[test].date.min() == dates[-1]
    with pytest.raises(ValueError):
        locked_split(dev, ext.iloc[2:], cfg)


def test_pbo_combinatorics():
    x = pd.DataFrame(np.random.default_rng(1).normal(size=(60, 5)))
    r = pbo(x, 8)
    assert r["trials"] == math.comb(8, 4)
    assert 0 <= r["pbo"] <= 1
    with pytest.raises(ValueError):
        pbo(x, 7)


def test_pbo_unstable_leader():
    noise = np.tile([0.01, -0.01], 20)
    signal = np.repeat([0.02, -0.02], 20)
    d = pd.DataFrame(dict(a=noise + signal, b=noise - signal))
    assert pbo(d, 2)["pbo"] == 1


def test_bootstrap_is_paired_and_repeatable():
    x = np.linspace(-1, 1, 200)
    d = pd.DataFrame(dict(a=x, b=x, c=0.1))
    r = bootstrap(d, 10, 101)
    assert r.lo.iloc[0] == r.lo.iloc[1]
    assert np.isclose(r.hi.iloc[2], 0.1)
    pd.testing.assert_frame_equal(r, bootstrap(d, 10, 101))


def test_regime_classified_using_last_close():
    px = pd.Series(np.arange(100, 320, dtype=float))
    s = regime(px)
    assert s.iloc[:200].isna().all() and s.iloc[-1] == "up"
    px.iloc[-2] *= 0.5
    assert regime(px).iloc[-1] == "volatile"
    pd.testing.assert_series_equal(s.iloc[:-1], regime(px).iloc[:-1])


def test_lot_rule_limits_exposure_and_skips_unaffordable():
    b = Book("risk", 10_000_000, 5, 10)
    b.to_buy = list("ABCDEF")
    bars = {s: SimpleNamespace(close=50 if s == "A" else 10) for s in b.to_buy}
    hist = pd.DataFrame({s: np.tile([0.01, -0.01], 30) for s in bars})
    budget = lot_risk(b, b.capital, bars, hist, settings(5)["costs"])
    assert "A" not in budget and len(budget) == 5
    assert max(budget.values()) <= 0.3 * b.capital and sum(budget.values()) <= b.capital
    assert not lot_risk(b, b.capital, bars, hist.iloc[:20], settings(5)["costs"])


def test_one_position_risk_sizing():
    b = Book("risk", 2_000_000, 1, 10)
    b.to_buy = ["AAA"]
    hist = pd.DataFrame({"AAA": np.tile([0.01, -0.01], 30)})
    args = (b, b.capital, {"AAA": SimpleNamespace(close=3)})
    a = lot_risk(*args, hist, settings(1)["costs"])
    z = lot_risk(*args, hist * 4, settings(1)["costs"])
    assert 0 < z["AAA"] < a["AAA"] <= b.capital


def test_partial_sell_does_not_count_as_closed():
    trades = [dict(symbol="AAA", side=s, shares=q) for s, q in [("buy", 200), ("sell", 100), ("sell", 100)]]
    assert closed_positions(trades[:2]) == 0 and closed_positions(trades) == 1


def test_attribution_preserves_total(tmp_path):
    from src.research.bridge import attribution

    pd.DataFrame({"snapshot_k1": [4.0], "aligned_k1": [3.0], "snapshot_k5": [2.0], "aligned_k5": [2.0]}).to_csv(
        tmp_path / "snapshot_nav.csv"
    )
    pd.DataFrame({f"{key}_k{k}": [1.1] for key in ("no_flow_1", "full_1", "full_pair") for k in [1, 5]}).to_csv(
        tmp_path / "ablation_nav.csv"
    )
    attribution(tmp_path)
    result = pd.read_csv(tmp_path / "bridge.csv")
    assert np.allclose(result.groupby("k").change.sum(), [-2.9, -0.9])


def test_holdout_protocol_rejects_changes(tmp_path, monkeypatch):
    from src.research import robustness

    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "holdout.json").write_text("{}")
    monkeypatch.setattr(robustness, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="protocol"):
        robustness.protocol()


def test_replayed_nav_rejects_changed_series(tmp_path):
    from src.research.robustness import verify_replay

    dates = pd.date_range("2021-04-02", periods=4)
    df = pd.DataFrame({f"full_pair_k{k}": [1.0, 1.0, 1.0, 1.0] for k in (1, 5)}, index=dates)
    df.to_csv(tmp_path / "ablation_nav.csv")
    with pytest.raises(ValueError, match="mismatch"):
        verify_replay(pd.DataFrame({"lightgbm_h10_k1": [1.0, 1.0, 1.0, 1.2]}, index=dates), tmp_path)


def test_fold_cache_integrity(tmp_path):
    from src.research.robustness import load_fold, save_fold

    frame = pd.DataFrame({"date": pd.to_datetime(["2025-02-03"]), "symbol": ["ABC"], "full_1": [0.8]})
    path = tmp_path / "fold.parquet"
    assert load_fold(path, frame) is None
    save_fold(path, frame)
    pd.testing.assert_frame_equal(load_fold(path, frame), frame)
    assert load_fold(path, frame.assign(symbol="DEF")) is None
    path.write_bytes(b"partial")
    assert load_fold(path, frame) is None


def test_cache_rejects_changed_features(tmp_path):
    from src.research.robustness import cache_directory

    frame = pd.DataFrame(dict(date=[pd.Timestamp("2020-01-01")], symbol=["AAA"], ret_fwd_10=[0.1]))
    x = pd.DataFrame(dict(a=[1.0]))
    y = pd.Series([1.0])
    assert cache_directory(tmp_path, frame, x, y) != cache_directory(tmp_path, frame, x + 1, y)
    assert cache_directory(tmp_path, frame, x, y) != cache_directory(tmp_path, frame, x, y + 1)


def test_snapshot_preserves_membership_for_current_names():
    from src.research.bridge import snapshot_eligibility

    dates = pd.date_range("2025-01-01", periods=5)
    bars = pd.DataFrame(dict(date=dates, symbol=["AAA", "AAA", "AAA", "BBB", "CCC"]))
    current = pd.DataFrame(dict(symbol=["AAA", "BBB", "CCC"], status=["normal", "unknown", "normal"]))
    members = pd.DataFrame(dict(symbol=["AAA", "ZZZ"], start=[dates[1], dates[2]], end=[dates[1], dates[4]]))
    assert snapshot_eligibility(bars, current, members).tolist() == [False, True, False, False, True]
