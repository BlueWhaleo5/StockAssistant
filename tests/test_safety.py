"""Các lớp bảo vệ: mã lạ, URL ngoài danh sách, dữ liệu vô lý, pickle bị thay, token trong log, sức khoẻ."""
import sqlite3

import pandas as pd
import pytest

from daily_run import another_running, health_warnings
from src.data.sources import _sanity
from src.data.sources._http import SourceError, check_url
from src.storage.db import SCHEMA
from src.utils.safety import UnsafeError, check_symbol, load_pickle, redact, save_pickle


@pytest.mark.parametrize("bad", ["../etc", "FPT\\x", "C:", "", "A B", "x" * 20])
def test_bad_symbols_rejected(bad):
    with pytest.raises(UnsafeError):
        check_symbol(bad)


def test_good_symbols():
    assert check_symbol(" fpt ") == "FPT" and check_symbol("FUEKIV30") == "FUEKIV30"


@pytest.mark.parametrize("url", ["http://trading.vietcap.com.vn/api", "https://evil.com/x",
                                 "https://trading.vietcap.com.vn.evil.com/"])
def test_url_allowlist(url):
    with pytest.raises(SourceError):
        check_url(url)
    check_url("https://trading.vietcap.com.vn/api/price")


def _frame(**over):
    df = pd.DataFrame({"date": pd.bdate_range("2026-10-01", periods=5), "open": 10.0, "high": 11.0,
                       "low": 9.0, "close": 10.5, "volume": 100})
    for k, v in over.items():
        df[k] = v
    return df


def test_sanity_rejects_nonsense():
    end = pd.Timestamp("2026-10-07")
    _sanity(_frame(), "FPT", "KBS", end)
    for bad in [_frame(close=-1.0), _frame(volume=-5), _frame(high=5.0)]:
        with pytest.raises(SourceError):
            _sanity(bad, "FPT", "KBS", end)
    with pytest.raises(SourceError):
        _sanity(_frame(), "FPT", "KBS", pd.Timestamp("2026-09-01"))       # ngày ở tương lai


def test_pickle_hash(tmp_path):
    p = tmp_path / "m.pkl"
    save_pickle(p, {"a": 1})
    assert load_pickle(p) == {"a": 1}
    p.write_bytes(p.read_bytes() + b"x")
    with pytest.raises(UnsafeError):
        load_pickle(p)
    (tmp_path / "m.pkl.sha256").unlink()
    with pytest.raises(UnsafeError):
        load_pickle(p)


def test_redact():
    tok = "123456:ABCdefGHIjklMNOpqrSTUvwx"
    msg = f"Connection error https://api.telegram.org/bot{tok}/sendMessage"
    assert tok not in redact(msg, tok) and tok not in redact(msg)


def _runs(rows):
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA)
    conn.executemany("INSERT INTO runs (started_at, status) VALUES (?, ?)", rows)
    return conn


def test_health():
    ok = _runs([("2026-11-02T15:30:00+07:00", "success"), ("2026-11-03T15:30:00+07:00", "success")])
    assert health_warnings(ok, pd.Timestamp("2026-11-04")) == []
    bad = _runs([("2026-10-26T15:30:00+07:00", "success"), ("2026-11-02T15:30:00+07:00", "failed"),
                 ("2026-11-03T15:30:00+07:00", "failed")])
    w = health_warnings(bad, pd.Timestamp("2026-11-04"))
    assert any("2 lần" in x for x in w) and any("ngày làm việc" in x for x in w)


def test_lock():
    now = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh")
    assert another_running(_runs([(now.isoformat(timespec="seconds"), "running")]))
    old = (now - pd.Timedelta(hours=5)).isoformat(timespec="seconds")
    assert not another_running(_runs([(old, "running")]))
