import pandas as pd
import pytest

from scripts import personal_check as pc


def fixture_seal():
    return {"evidence": {"end": pc.ORIGIN, "close": 100, "ma200": 110}}


def test_lock(tmp_path):
    key = pc.lock(tmp_path, fixture_seal())
    spec = pc.check(tmp_path, key)["definition"]
    assert spec["slots"] == 1 and not spec["trading"]
    d = pd.read_csv(tmp_path / "initial.csv")
    assert d.groupby("method").size().eq(9).all() and d.method.nunique() == 36
    assert d.cash.eq(d.capital).all() and d.positions.eq(0).all()
    with pytest.raises(FileExistsError):
        pc.lock(tmp_path, fixture_seal())
    (tmp_path / "initial.csv").write_text("changed")
    with pytest.raises(ValueError):
        pc.check(tmp_path, key)


def test_dates():
    day = pd.Timestamp("2026-12-31 09:00")
    for t in ("2026-12-30", "2026-12-31", "2027-01-01"):
        with pytest.raises(ValueError):
            pc.eligible_date(t, day)
    pc.eligible_date("2026-12-31", day + pd.Timedelta(hours=8))


def test_random_stable():
    frame = pd.DataFrame(
        dict(
            date=pd.to_datetime(["2026-12-30"] * 3),
            symbol=["ABC", "XYZ", "BBB"],
            ridge=[1, 2, 3],
            beat=[3, 1, 2],
            ret_20=[2, 1, 3],
        )
    )
    new = pd.concat([frame, frame.assign(date=pd.Timestamp("2026-12-31"))])
    a, b = dict(pc.rankings(frame, frame)), dict(pc.rankings(new, new))
    for k, v in a.items():
        assert v[frame.date[0]] == b[k][frame.date[0]]
    assert a["P36_fit"] == a["P24"]


def test_replay(monkeypatch, tmp_path):
    monkeypatch.setattr(pc, "CAPITALS", (2000000, 10000000))
    monkeypatch.setattr(pc, "SEEDS", (1, 2))
    info = pc.check(tmp_path, pc.lock(tmp_path, fixture_seal()))
    dates = pd.date_range(end=pc.ORIGIN, periods=201).append(pd.date_range("2026-12-31", periods=5))
    ix = pd.DataFrame({"close": [100.0] * 201 + [110.0] * 5}, index=dates)
    bars = pd.DataFrame(
        dict(
            date=dates,
            symbol="AAA",
            open=10.0,
            close=10.0,
            volume=200000,
            open_capacity=2000,
            reference=10.0,
            vnindex=90.0,
            vn30=ix.close.values,
            split=1,
            dividend=0,
        )
    )
    p = bars[pc.KEY].assign(ridge=1.0, beat=1.0, ret_20=0.1)

    def run(n):
        return pc.advance(tmp_path, info, p.iloc[:n], bars.iloc[:n], p.iloc[:n], ix.iloc[:n])

    first = run(202)
    assert pd.read_csv(first / "fills.csv").empty
    result = run(206)
    f = pd.read_csv(result / "fills.csv")
    assert len(f) == 12 and f.date.eq("2027-01-01").all() and f.shares.mod(100).eq(0).all()
    assert run(206) == result
    assert pd.read_csv(result / "journal.csv").positions.max() == 1
    bars.loc[202, "open"] = 11
    with pytest.raises(ValueError, match="Revised decision history"):
        run(206)
