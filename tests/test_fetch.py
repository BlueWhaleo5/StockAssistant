import pandas as pd

from src.data import fetch


def _df(dates, closes):
    return pd.DataFrame({"date": pd.to_datetime(dates), "open": closes, "high": closes,
                         "low": closes, "close": closes, "volume": [1] * len(dates)})


def test_merge_new_prefers_new_and_measures_drift():
    old = _df(["2026-10-13", "2026-10-14"], [100.0, 101.0])
    new = _df(["2026-10-14", "2026-10-15"], [103.0, 104.0])
    merged, drift = fetch.merge_new(old, new)
    assert list(merged["close"]) == [100.0, 103.0, 104.0]
    assert round(drift, 4) == round(103 / 101 - 1, 4)


def test_merge_new_empty_old():
    new = _df(["2026-10-15"], [104.0])
    merged, drift = fetch.merge_new(pd.DataFrame(columns=fetch.COLUMNS), new)
    assert len(merged) == 1 and drift == 0.0


def test_year_chunks_cover_range():
    chunks = list(fetch._year_chunks(pd.Timestamp("2018-01-01"), pd.Timestamp("2020-03-01")))
    assert chunks[0][0] == pd.Timestamp("2018-01-01")
    assert chunks[-1][1] == pd.Timestamp("2020-03-01")
    for (a1, b1), (a2, _) in zip(chunks, chunks[1:]):
        assert a2 == b1 + pd.Timedelta(days=1)


def test_multi_year_chunk_is_single_request():
    chunks = list(fetch._year_chunks(pd.Timestamp("2018-01-01"), pd.Timestamp("2026-11-02"),
                                     fetch.CHUNK_YEARS))
    assert chunks == [(pd.Timestamp("2018-01-01"), pd.Timestamp("2026-11-02"))]


def test_update_symbol_reloads_full_history_after_adjustment(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "raw_file", lambda s: tmp_path / f"{s}.parquet")
    start_date = pd.Timestamp(fetch.get_settings()["market"]["start_date"])
    old = _df(["2026-10-13", "2026-10-14", "2026-10-15"], [100.0, 100.0, 100.0])
    old.to_parquet(tmp_path / "FPT.parquet", index=False)
    calls = []

    def fake_fetch(symbol, start, end):
        calls.append(pd.Timestamp(start))
        if pd.Timestamp(start) == start_date:       # tải lại toàn bộ: giá quá khứ đã điều chỉnh
            return _df(["2026-10-13", "2026-10-14", "2026-10-15", "2026-10-16"], [90.0, 90.0, 90.0, 91.0])
        return _df(["2026-10-15", "2026-10-16"], [90.0, 91.0])   # chồng lấn lệch 10%

    monkeypatch.setattr(fetch, "fetch_history", fake_fetch)
    assert fetch.update_symbol("FPT") == 1
    assert calls[-1] == start_date
    saved = pd.read_parquet(tmp_path / "FPT.parquet")
    assert list(saved["close"]) == [90.0, 90.0, 90.0, 91.0]   # không còn trộn giá cũ và giá đã điều chỉnh


def test_update_symbol_incremental(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "raw_file", lambda s: tmp_path / f"{s}.parquet")
    calls = []

    def fake_fetch(symbol, start, end):
        calls.append(pd.Timestamp(start))
        return _df(["2026-10-14", "2026-10-15"], [101.0, 102.0])

    monkeypatch.setattr(fetch, "fetch_history", fake_fetch)
    assert fetch.update_symbol("FPT") == 2          # lần đầu: tải từ start_date
    assert fetch.update_symbol("FPT") == 0          # lần hai: không có phiên mới
    assert calls[1] == pd.Timestamp("2026-10-15") - pd.Timedelta(days=fetch.OVERLAP_DAYS)
