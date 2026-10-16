"""Kiểm tra nhanh hai nguồn KBS và VCI trên máy của bạn.

Chạy: python -m src.data.probe
Không ghi file nào. Gửi lại toàn bộ output để đối chiếu.
"""
from __future__ import annotations

import pandas as pd

from src.data.sources import SourceError, get_daily

SYMBOLS = ["FPT", "VNINDEX"]


def main() -> None:
    pd.set_option("display.width", 120)
    end = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()
    start = end - pd.Timedelta(days=30)
    results: dict[tuple[str, str], pd.DataFrame] = {}

    for sym in SYMBOLS:
        for src in ["KBS", "VCI"]:
            print(f"\n=== {sym} từ {src} ===")
            try:
                df = get_daily(sym, start, end, src)
                results[(sym, src)] = df
                print(f"{len(df)} phiên, {df['date'].min():%Y-%m-%d} → {df['date'].max():%Y-%m-%d}")
                print(df.tail(3).to_string(index=False))
            except SourceError as exc:
                print(f"LỖI: {exc}")

    print("\n=== So sánh giá đóng cửa KBS và VCI ===")
    for sym in SYMBOLS:
        a, b = results.get((sym, "KBS")), results.get((sym, "VCI"))
        if a is None or b is None:
            print(f"{sym}: thiếu một nguồn, bỏ qua")
            continue
        m = a.merge(b, on="date", suffixes=("_kbs", "_vci"))
        diff = ((m["close_kbs"] / m["close_vci"]) - 1).abs()
        print(f"{sym}: {len(m)} ngày chung, lệch close lớn nhất {diff.max() * 100:.3f}%")


if __name__ == "__main__":
    main()
