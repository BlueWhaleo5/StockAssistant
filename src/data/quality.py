"""Giai đoạn 1: kiểm tra chất lượng dữ liệu thô.

Lịch giao dịch lấy từ các ngày có dữ liệu VN-Index, nên nghỉ lễ và Tết không bị báo nhầm.
Mỗi mã được so với lịch này để tìm phiên thiếu hoặc phiên thừa.

Chạy: python -m src.data.quality             (chỉ in mã có cảnh báo)
      python -m src.data.quality --verbose   (in mọi mã)
"""
from __future__ import annotations

import argparse
from collections import Counter

import pandas as pd

from src.config import get_path, get_settings
from src.data.sources import INDICES

PRICE_LIMIT_HOSE = 0.07   # biên độ ±7%
LIMIT_SLACK = 0.005       # sai số làm tròn bước giá
MAX_GAP_DAYS = 12         # chỉ dùng khi không có lịch giao dịch; Tết có thể nghỉ tới 10 ngày lịch
MAX_LISTED = 10           # số ngày tối đa in ra cho mỗi loại cảnh báo


def _dates(series: pd.Series) -> str:
    items = list(pd.to_datetime(series).dt.strftime("%Y-%m-%d"))
    more = f" (+{len(items) - MAX_LISTED} ngày khác)" if len(items) > MAX_LISTED else ""
    return ", ".join(items[:MAX_LISTED]) + more


def check(df: pd.DataFrame, symbol: str, calendar: pd.DatetimeIndex | None = None) -> list[str]:
    issues: list[str] = []
    if df.empty:
        return ["không có dữ liệu"]

    dup = df.loc[df["date"].duplicated(), "date"]
    if not dup.empty:
        issues.append(f"{len(dup)} ngày trùng: {_dates(dup)}")
    if not df["date"].is_monotonic_increasing:
        issues.append("ngày chưa sắp xếp tăng dần")

    prices = df[["open", "high", "low", "close"]]
    bad_price = ((prices <= 0) | prices.isna()).any(axis=1)
    if bad_price.any():
        issues.append(f"{int(bad_price.sum())} dòng giá <= 0 hoặc trống: {_dates(df.loc[bad_price, 'date'])}")

    hi = prices.max(axis=1)
    lo = prices.min(axis=1)
    bad_range = (df["high"] < hi) | (df["low"] > lo)
    if bad_range.any():
        rows = df.loc[bad_range, ["date", "open", "high", "low", "close"]]
        detail = "; ".join(f"{r.date:%Y-%m-%d} O={r.open} H={r.high} L={r.low} C={r.close}"
                           for r in rows.head(MAX_LISTED).itertuples())
        issues.append(f"{len(rows)} dòng high/low không bao open/close: {detail}")

    if (df["volume"] < 0).any():
        issues.append("khối lượng âm")

    if symbol.upper() not in INDICES:
        change = df["close"].pct_change().abs()
        jumps = df.loc[change > PRICE_LIMIT_HOSE + LIMIT_SLACK, "date"]
        if not jumps.empty:
            issues.append(f"biến động vượt biên độ: {_dates(jumps)} "
                          "(kiểm tra ngày chia cổ tức/tách hoặc mã không ở HOSE)")

    if calendar is not None:
        own = pd.DatetimeIndex(df["date"])
        cal = calendar[(calendar >= own.min()) & (calendar <= own.max())]
        missing = cal.difference(own)
        extra = own.difference(calendar)
        if len(missing):
            issues.append(f"thiếu {len(missing)} phiên so với lịch: {_dates(pd.Series(missing))}")
        if len(extra):
            issues.append(f"thừa {len(extra)} phiên không có trong lịch: {_dates(pd.Series(extra))}")
    else:
        gaps = df["date"].diff().dt.days
        for i in gaps[gaps > MAX_GAP_DAYS].index[:MAX_LISTED]:
            issues.append(f"khoảng trống {int(gaps[i])} ngày trước {df.loc[i, 'date']:%Y-%m-%d}")
    return issues


def load_calendar() -> pd.DatetimeIndex | None:
    path = get_path("raw") / f"{get_settings()['market']['index']}.parquet"
    if not path.exists():
        return None
    return pd.DatetimeIndex(pd.read_parquet(path, columns=["date"])["date"]).unique().sort_values()


def _kind(msg: str) -> str:
    """Nhóm cảnh báo theo vài từ đầu, bỏ phần số và ngày cụ thể."""
    words = [w for w in msg.split(":")[0].split() if not w[0].isdigit()]
    return " ".join(words[:4])


def main() -> None:
    parser = argparse.ArgumentParser(description="Kiểm tra chất lượng dữ liệu thô")
    parser.add_argument("--verbose", action="store_true", help="in cả mã không có cảnh báo")
    args = parser.parse_args()

    files = sorted(get_path("raw").glob("*.parquet"))
    if not files:
        raise SystemExit("Chưa có dữ liệu. Chạy trước: python -m src.data.fetch")
    calendar = load_calendar()
    if calendar is None:
        print("Không tìm thấy dữ liệu chỉ số, kiểm tra khoảng trống theo ngưỡng ngày lịch.")

    total, flagged, kinds = 0, 0, Counter()
    for f in files:
        df = pd.read_parquet(f)
        issues = check(df, f.stem, calendar)
        if issues or args.verbose:
            span = f"{df['date'].min():%Y-%m-%d} → {df['date'].max():%Y-%m-%d}" if not df.empty else "-"
            print(f"\n{f.stem}: {len(df)} phiên, {span}")
            for msg in issues:
                print(f"  - {msg}")
            if not issues:
                print("  OK")
        total += len(issues)
        flagged += bool(issues)
        kinds.update(_kind(msg) for msg in issues)
    print(f"\n{len(files)} mã, {flagged} mã có cảnh báo, tổng cộng {total} cảnh báo.")
    for kind, n in kinds.most_common():
        print(f"  {kind}: {n} mã")


if __name__ == "__main__":
    main()
