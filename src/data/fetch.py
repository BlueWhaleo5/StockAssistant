"""Giai đoạn 1: tải và cập nhật dữ liệu giá ngày.

Chạy: python -m src.data.fetch                 (cập nhật tăng dần mọi mã)
      python -m src.data.fetch --full          (tải lại toàn bộ lịch sử)
      python -m src.data.fetch --symbols FPT   (chỉ một vài mã)

Đầu ra: data/raw/<SYMBOL>.parquet với cột date, open, high, low, close, volume.

Lưu ý: KBS điều chỉnh ngược giá quá khứ sau cổ tức hoặc tách cổ phiếu. Khi phần
dữ liệu chồng lấn lệch nhiều so với file đang lưu, chương trình sẽ cảnh báo và bạn
nên chạy --full cho mã đó để lịch sử nhất quán.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.config import get_path, get_settings
from src.data.sources import COLUMNS, NoDataError, SourceError, get_daily
from src.utils.logging import get_logger

log = get_logger(__name__)
OVERLAP_DAYS = 10          # tải lại 10 ngày gần nhất để ghi đè bản chưa chốt
ADJUST_TOLERANCE = 0.01    # lệch quá 1% ở phần chồng lấn thì coi là giá đã điều chỉnh


def raw_file(symbol: str) -> Path:
    return get_path("raw") / f"{symbol.upper()}.parquet"


def _year_chunks(start: pd.Timestamp, end: pd.Timestamp):
    cur = start
    while cur <= end:
        stop = min(end, cur + pd.DateOffset(years=1) - pd.Timedelta(days=1))
        yield cur, stop
        cur = stop + pd.Timedelta(days=1)


def fetch_history(symbol: str, start, end, sources: list[str] | None = None) -> pd.DataFrame:
    """Tải [start, end] theo từng năm, thử lần lượt các nguồn. Rỗng nếu không có phiên nào."""
    market = get_settings()["market"]
    sources = sources or [market["source"], market.get("fallback_source")]
    sources = [s for s in sources if s]
    start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()

    last_error: Exception | None = None
    for source in sources:
        parts = []
        try:
            for a, b in _year_chunks(start, end):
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

    if old.empty:
        start = pd.Timestamp(get_settings()["market"]["start_date"])
    else:
        start = old["date"].max() - pd.Timedelta(days=OVERLAP_DAYS)

    new = fetch_history(symbol, start, today)
    if new.empty:
        return 0
    merged, drift = merge_new(old, new)
    if drift > ADJUST_TOLERANCE:
        log.warning("%s: giá chồng lấn lệch %.1f%%, có thể do điều chỉnh cổ tức/tách. "
                    "Nên chạy: python -m src.data.fetch --full --symbols %s", symbol, drift * 100, symbol)
    merged.to_parquet(path, index=False)
    return len(merged) - len(old)


def main() -> None:
    parser = argparse.ArgumentParser(description="Cập nhật dữ liệu giá ngày")
    parser.add_argument("--full", action="store_true", help="tải lại toàn bộ lịch sử")
    parser.add_argument("--symbols", nargs="*", help="chỉ cập nhật các mã này")
    args = parser.parse_args()

    market = get_settings()["market"]
    symbols = args.symbols or (market["symbols"] + [market["index"]])
    log.info("Cập nhật %d mã vào %s", len(symbols), get_path("raw"))
    failed = []
    for sym in symbols:
        try:
            added = update_symbol(sym, full=args.full)
            log.info("%s: +%d phiên", sym, added)
        except SourceError as exc:
            failed.append(sym)
            log.error("%s: %s", sym, exc)
    if failed:
        raise SystemExit(f"Lỗi khi cập nhật: {', '.join(failed)}")


if __name__ == "__main__":
    main()
