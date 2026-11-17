"""Giai đoạn 1 và 2.5: tải và cập nhật dữ liệu giá ngày.

Chạy: python -m src.data.fetch                 (cập nhật tăng dần mọi mã đang theo dõi)
      python -m src.data.fetch --full          (tải lại toàn bộ lịch sử)
      python -m src.data.fetch --symbols FPT   (chỉ một vài mã)

Mã đang theo dõi = danh sách trong data/universe.parquet (python -m src.data.universe)
cộng nhóm đối chứng market.symbols và chỉ số market.index.

Đầu ra: data/raw/<SYMBOL>.parquet với cột date, open, high, low, close, volume.

Lưu ý: KBS điều chỉnh ngược giá quá khứ sau cổ tức hoặc tách cổ phiếu. Khi phần
dữ liệu chồng lấn lệch nhiều so với file đang lưu, mã đó được tải lại toàn bộ lịch sử
để giá quá khứ nhất quán với giá mới.
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

import pandas as pd

from src.config import get_path, get_settings
from src.data.sources import COLUMNS, NoDataError, SourceError, get_daily
from src.data.universe import tracked_symbols
from src.utils.logging import get_logger
from src.utils.safety import check_symbol

log = get_logger(__name__)
OVERLAP_DAYS = 10          # tải lại 10 ngày gần nhất để ghi đè bản chưa chốt
ADJUST_TOLERANCE = 0.01    # lệch quá 1% ở phần chồng lấn thì coi là giá đã điều chỉnh
CHUNK_YEARS = 10           # một yêu cầu trả đủ 2018 → nay (đã đối chiếu khớp với tải từng năm)
PROGRESS_EVERY = 50        # in tiến độ sau mỗi N mã


def raw_file(symbol: str) -> Path:
    return get_path("raw") / f"{check_symbol(symbol)}.parquet"


def _year_chunks(start: pd.Timestamp, end: pd.Timestamp, years: int = 1):
    cur = start
    while cur <= end:
        stop = min(end, cur + pd.DateOffset(years=years) - pd.Timedelta(days=1))
        yield cur, stop
        cur = stop + pd.Timedelta(days=1)


def fetch_history(symbol: str, start, end, sources: list[str] | None = None) -> pd.DataFrame:
    """Tải [start, end] theo từng khối CHUNK_YEARS năm, thử lần lượt các nguồn. Rỗng nếu không có phiên nào."""
    market = get_settings()["market"]
    sources = sources or [market["source"], market.get("fallback_source")]
    sources = [s for s in sources if s]
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()

    last_error: Exception | None = None
    for source in sources:
        parts = []
        try:
            for a, b in _year_chunks(start, end, CHUNK_YEARS):
                try:
                    parts.append(get_daily(symbol, a, b, source))
                except NoDataError:
                    continue
            if not parts:
                return pd.DataFrame(columns=COLUMNS)
            df = pd.concat(parts).drop_duplicates("date", keep="last")
            log.debug("%s: %d dòng từ %s", symbol, len(df), source)
            return df.sort_values("date").reset_index(drop=True)
        except SourceError as exc:
            last_error = exc
            log.warning("%s: nguồn %s lỗi (%s), thử nguồn tiếp theo", symbol, source, exc)
    raise SourceError(f"{symbol}: mọi nguồn đều lỗi") from last_error


def merge_new(old: pd.DataFrame, new: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Ghép dữ liệu, bản mới thắng ở ngày trùng. Trả về (bảng ghép, độ lệch close lớn nhất ở phần chồng lấn)."""
    if old.empty:
        return new.reset_index(drop=True), 0.0
    overlap = old.merge(new, on="date", suffixes=("_old", "_new"))
    drift = 0.0
    if not overlap.empty:
        drift = float(((overlap["close_new"] / overlap["close_old"]) - 1).abs().max())
    merged = (pd.concat([old, new]).drop_duplicates("date", keep="last")
              .sort_values("date").reset_index(drop=True))
    return merged[COLUMNS], drift


def update_symbol(symbol: str, full: bool = False) -> int:
    """Cập nhật một mã, trả về số phiên mới được thêm."""
    path = raw_file(symbol)
    today = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()
    old = pd.read_parquet(path) if path.exists() and not full else pd.DataFrame(columns=COLUMNS)

    history_start = pd.Timestamp(get_settings()["market"]["start_date"])
    start = history_start if old.empty else old["date"].max() - pd.Timedelta(days=OVERLAP_DAYS)

    new = fetch_history(symbol, start, today)
    if new.empty:
        return 0
    merged, drift = merge_new(old, new)
    if drift > ADJUST_TOLERANCE:
        log.info("%s: giá chồng lấn lệch %.1f%% (điều chỉnh cổ tức/tách), tải lại toàn bộ lịch sử",
                 symbol, drift * 100)
        full_history = fetch_history(symbol, history_start, today)
        if not full_history.empty:
            merged = full_history
    merged.to_parquet(path, index=False)
    return len(merged) - len(old)


def update_many(symbols: list[str], full: bool = False) -> list[str]:
    """Cập nhật nhiều mã, trả về danh sách mã lỗi (không dừng giữa chừng)."""
    pause = get_settings()["market"].get("request_pause", 0)
    log.info("Cập nhật %d mã vào %s", len(symbols), get_path("raw"))
    failed, empty, total_added = [], [], 0
    started = time.monotonic()
    for i, sym in enumerate(symbols, 1):
        try:
            added = update_symbol(sym, full=full)
            total_added += added
            if not raw_file(sym).exists():
                empty.append(sym)
            log.debug("%s: +%d phiên", sym, added)
        except SourceError as exc:
            failed.append(sym)
            log.error("%s: %s", sym, exc)
        if i % PROGRESS_EVERY == 0 or i == len(symbols):
            log.info("Đã xử lý %d/%d mã (%.0f giây)", i, len(symbols), time.monotonic() - started)
        if pause and i < len(symbols):
            time.sleep(pause)

    log.info("Xong: +%d phiên trên %d mã", total_added, len(symbols) - len(failed))
    if empty:
        log.warning("Không có dữ liệu: %s", ", ".join(empty))
    return failed


def main() -> None:
    parser = argparse.ArgumentParser(description="Cập nhật dữ liệu giá ngày")
    parser.add_argument("--full", action="store_true", help="tải lại toàn bộ lịch sử")
    parser.add_argument("--symbols", nargs="*", help="chỉ cập nhật các mã này")
    args = parser.parse_args()
    symbols = [s.upper() for s in args.symbols] if args.symbols else tracked_symbols()
    failed = update_many(symbols, full=args.full)
    if failed:
        raise SystemExit(f"Lỗi khi cập nhật: {', '.join(failed)}")


if __name__ == "__main__":
    main()
