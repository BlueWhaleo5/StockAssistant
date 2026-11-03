"""Test chuẩn hoá dữ liệu từ nguồn, giả lập phản hồi API (không gọi mạng)."""
import pandas as pd
import pytest

from src.data import sources
from src.data.sources import NoDataError, get_daily, kbs, vci


def _kbs_payload():
    # Phiên mới nhất xuất hiện hai lần; dòng sau là bản đã chốt.
    return {"data_day": [
        {"t": "2026-10-15 00:00", "o": 100000, "h": 102000, "l": 99000, "c": 101000, "v": 1000},
        {"t": "2026-10-15 00:00", "o": 100000, "h": 102500, "l": 99000, "c": 101500, "v": 1200},
        {"t": "2026-10-14 00:00", "o": 98000, "h": 100000, "l": 97500, "c": 99500, "v": 900},
    ]}


def test_kbs_normalizes_and_scales(monkeypatch):
    monkeypatch.setattr(kbs, "request_json", lambda *a, **k: _kbs_payload())
    df = get_daily("fpt", "2026-10-01", "2026-10-16", "KBS")
    assert list(df.columns) == sources.COLUMNS
    assert df["date"].is_monotonic_increasing and df["date"].is_unique
    assert df.iloc[-1]["close"] == 101.5          # bản chốt, đơn vị nghìn đồng
    assert df.iloc[-1]["volume"] == 1200


def test_index_not_scaled(monkeypatch):
    payload = {"data_day": [{"t": "2026-10-15", "o": 1650.1, "h": 1660, "l": 1640, "c": 1655.5, "v": 5}]}
    monkeypatch.setattr(kbs, "request_json", lambda *a, **k: payload)
    df = get_daily("VNINDEX", "2026-10-01", "2026-10-16", "KBS")
    assert df.iloc[0]["close"] == 1655.5


def test_vci_unix_time(monkeypatch):
    ts = int(pd.Timestamp("2026-10-15 07:00", tz="Asia/Ho_Chi_Minh").timestamp())
    payload = [{"t": [ts], "o": [100000], "h": [101000], "l": [99000], "c": [100500], "v": [10]}]
    monkeypatch.setattr(vci, "request_json", lambda *a, **k: payload)
    df = get_daily("FPT", "2026-10-01", "2026-10-16", "VCI")
    assert df.iloc[0]["date"] == pd.Timestamp("2026-10-15")
    assert df.iloc[0]["close"] == 100.5


def test_empty_raises(monkeypatch):
    monkeypatch.setattr(kbs, "request_json", lambda *a, **k: {"data_day": []})
    with pytest.raises(NoDataError):
        get_daily("FPT", "2026-10-17", "2026-10-18", "KBS")


def test_vci_listing_info_batches(monkeypatch):
    sent = []

    def fake(method, url, headers, json):
        sent.append(json["symbols"])
        return [{"listingInfo": {"symbol": s, "tradingStatus": "TRADING_ACTIVATED"}} for s in json["symbols"]]

    monkeypatch.setattr(vci, "request_json", fake)
    df = vci.listing_info(["A", "B", "C", "D", "E"], batch=2)
    assert sent == [["A", "B"], ["C", "D"], ["E"]]
    assert list(df["symbol"]) == ["A", "B", "C", "D", "E"]
