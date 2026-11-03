"""Test danh sách mã theo dõi, giả lập phản hồi VCI (không gọi mạng)."""
import pandas as pd
import pytest

from src.data import universe
from src.data.sources import vci
from src.data.sources._http import SourceError

SETTINGS = {
    "market": {"symbols": ["FPT", "VCB"], "index": "VNINDEX"},
    "universe": {"exchange": "HOSE", "refresh_days": 7},
}


def _listing():
    return pd.DataFrame([
        {"symbol": "FPT", "type": "STOCK", "board": "HSX", "organName": "FPT", "organShortName": "FPT",
         "icbCode2": "9500"},
        {"symbol": "ABC", "type": "STOCK", "board": "HSX", "organName": "A", "organShortName": "A",
         "icbCode2": "2300"},
        {"symbol": "XYZ", "type": "STOCK", "board": "HSX", "organName": "X", "organShortName": "X",
         "icbCode2": None},
        {"symbol": "E1VFVN30", "type": "ETF", "board": "HSX", "organName": "ETF", "organShortName": "ETF",
         "icbCode2": None},
        {"symbol": "SHS", "type": "STOCK", "board": "HNX", "organName": "S", "organShortName": "S",
         "icbCode2": None},
        {"symbol": "ROS", "type": "STOCK", "board": "DELISTED", "organName": "R", "organShortName": "R",
         "icbCode2": None},
    ])


def _info(symbols):
    status = {"FPT": "TRADING_ACTIVATED", "ABC": "TRADING_CONTROL_ACTIVATED", "XYZ": "SOMETHING_NEW"}
    return pd.DataFrame([{"symbol": s, "tradingStatus": status[s], "listedShare": 1000} for s in symbols])


@pytest.fixture
def fake(monkeypatch, tmp_path):
    monkeypatch.setattr(universe, "get_settings", lambda: SETTINGS)
    monkeypatch.setattr(universe, "universe_file", lambda: tmp_path / "universe.parquet")
    calls = {"n": 0}

    def list_symbols():
        calls["n"] += 1
        return _listing()

    monkeypatch.setattr(vci, "list_symbols", list_symbols)
    monkeypatch.setattr(vci, "listing_info", _info)
    return calls


def test_build_keeps_only_exchange_stocks_and_maps_status(fake):
    df = universe.build("HOSE", pd.Timestamp("2026-11-02"))
    assert list(df["symbol"]) == ["ABC", "FPT", "XYZ"]          # bỏ ETF, sàn khác, đã huỷ niêm yết
    assert list(df.columns) == universe.COLUMNS
    assert dict(zip(df["symbol"], df["status"])) == {"ABC": "control", "FPT": "normal", "XYZ": "unknown"}
    assert (df["snapshot_date"] == pd.Timestamp("2026-11-02")).all()


def test_classify_status_handles_missing():
    assert universe.classify_status(None) == "unknown"
    assert universe.classify_status(float("nan")) == "unknown"
    assert universe.classify_status("TRADING_SUSPENSION") == "suspended"


def test_refresh_reuses_fresh_snapshot(fake, monkeypatch):
    monkeypatch.setattr(universe, "_today", lambda: pd.Timestamp("2026-11-02"))
    universe.refresh()
    monkeypatch.setattr(universe, "_today", lambda: pd.Timestamp("2026-11-08"))
    universe.refresh()
    assert fake["n"] == 1                                        # 6 ngày < refresh_days: không gọi lại
    monkeypatch.setattr(universe, "_today", lambda: pd.Timestamp("2026-11-09"))
    universe.refresh()
    assert fake["n"] == 2
    universe.refresh(force=True)
    assert fake["n"] == 3


def test_refresh_keeps_old_on_source_error(fake, monkeypatch):
    monkeypatch.setattr(universe, "_today", lambda: pd.Timestamp("2026-11-02"))
    old = universe.refresh()

    def boom():
        raise SourceError("mạng lỗi")

    monkeypatch.setattr(vci, "list_symbols", boom)
    again = universe.refresh(force=True)
    pd.testing.assert_frame_equal(again, old)


def test_refresh_raises_without_old_snapshot(fake, monkeypatch):
    monkeypatch.setattr(vci, "list_symbols", lambda: pd.DataFrame())
    with pytest.raises(SourceError):
        universe.refresh()


def test_refresh_keeps_old_when_new_shrinks(fake, monkeypatch):
    monkeypatch.setattr(universe, "_today", lambda: pd.Timestamp("2026-11-02"))
    old = universe.refresh()
    monkeypatch.setattr(vci, "list_symbols", lambda: _listing().iloc[:1])   # chỉ còn FPT
    kept = universe.refresh(force=True)
    pd.testing.assert_frame_equal(kept, old)


def test_diff_reports_changes():
    old = pd.DataFrame({"symbol": ["AAA", "BBB"], "status": ["normal", "normal"]})
    new = pd.DataFrame({"symbol": ["BBB", "CCC"], "status": ["warning", "normal"]})
    msgs = " | ".join(universe.diff(old, new))
    assert "Mã mới: CCC" in msgs and "rời danh sách: AAA" in msgs and "BBB normal→warning" in msgs


def test_tracked_symbols(fake, monkeypatch):
    assert universe.tracked_symbols() == ["FPT", "VCB", "VNINDEX"]     # chưa có ảnh chụp
    monkeypatch.setattr(universe, "_today", lambda: pd.Timestamp("2026-11-02"))
    universe.refresh()
    assert universe.tracked_symbols() == ["ABC", "FPT", "VCB", "XYZ", "VNINDEX"]
