"""Giai đoạn 2.5: bộ lọc đột biến.

Chia mã của một ngày (hoặc mọi ngày, cho backtest) thành ba nhóm:
- buy:   có cờ đột biến tăng và đạt mọi điều kiện an toàn → ứng viên mua.
- watch: có cờ đột biến tăng nhưng chưa đạt điều kiện an toàn, hoặc mới niêm yết.
- warn:  có cờ đột biến giảm → chỉ dùng để cảnh báo mã đang giữ, không bao giờ gợi ý mua.

Cờ tăng:  value_spike (giá trị giao dịch ≥ value_spike_ratio lần TB20 và tăng ≥ price_move),
          new_high20 (đóng cửa trên đỉnh 20 phiên trước, giá tăng).
Cờ phụ:   new_high250, limit_up (chỉ để mô tả và để quy tắc backtest lọc thêm).
Cờ giảm:  limit_down (giảm sàn), value_drop (giá trị giao dịch đột biến và giảm ≥ price_move).

Điều kiện an toàn: thanh khoản TB20 ≥ min_avg_value_20d, 1 lô vừa vốn (trừ khi cho lô lẻ),
đủ min_listed_sessions phiên, không bị loại tay, và trạng thái không nằm trong
exclude_status/watch_status. Trạng thái chỉ có ảnh chụp hiện tại nên chỉ áp dụng khi
truyền `statuses` (gợi ý hằng ngày), không áp dụng trong backtest.

Chạy: python -m src.screener.scan                    (phiên mới nhất, có áp trạng thái)
      python -m src.screener.scan --date 2025-03-12  (một ngày trong quá khứ, không áp trạng thái)
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.config import get_path, get_settings
from src.data.universe import load as load_universe
from src.features.build import PRICE_UNIT

UP_FLAGS = ["value_spike", "new_high20"]
EXTRA_FLAGS = ["new_high250", "limit_up"]
DOWN_FLAGS = ["limit_down", "value_drop"]
CHECKS = ["liquidity", "price", "listed", "status", "excluded"]
GROUP_ORDER = {"buy": 0, "watch": 1, "warn": 2}


def safety_checks(features: pd.DataFrame, settings: dict,
                  statuses: pd.Series | None = None) -> pd.DataFrame:
    """Cột ok_<kiểm tra> (bool) cho mọi dòng, thêm cột status nếu có `statuses`."""
    cap, uni = settings["capital"], settings["universe"]
    f = features
    lot_cost = f["close"] * PRICE_UNIT * cap["lot_size"]
    checks = pd.DataFrame({
        "ok_liquidity": f["avg_value20"] >= uni["min_avg_value_20d"],
        "ok_price": pd.Series(True, index=f.index) if cap.get("allow_odd_lot") else lot_cost <= cap["amount"],
        "ok_listed": f["listed_sessions"] >= uni["min_listed_sessions"],
        "ok_status": pd.Series(True, index=f.index),
        "ok_excluded": ~f["symbol"].isin(uni.get("exclude") or []),
    }, index=f.index)
    if statuses is not None:
        blocked = set(uni.get("exclude_status") or []) | set(uni.get("watch_status") or [])
        status = f["symbol"].map(statuses).fillna("unknown")
        checks["ok_status"] = ~status.isin(blocked)
        checks["status"] = status
    return checks


def is_safe(checks: pd.DataFrame) -> pd.Series:
    return checks[[f"ok_{c}" for c in CHECKS]].all(axis=1)


def scan_frame(features: pd.DataFrame, settings: dict,
               statuses: pd.Series | None = None) -> pd.DataFrame:
    """Gắn cờ và nhóm cho mọi dòng của bảng đặc trưng; chỉ trả về dòng có ít nhất một cờ.

    statuses: Series symbol → status (normal, warning, ...). None thì bỏ qua kiểm tra trạng thái.
    Cột trả về: các cột của features, cờ (bool), ok_<kiểm tra> (bool), group, rank (trong nhóm buy
    của mỗi ngày, xếp theo value_ratio20 giảm dần, 1 là tốt nhất).
    """
    scr = settings["screener"]
    f = features
    up_day = f["ret_1"] > 0
    flags = pd.DataFrame({
        "value_spike": (f["value_ratio20"] >= scr["value_spike_ratio"]) & (f["ret_1"] >= scr["price_move"]),
        "new_high20": (f["breakout20"] > 0) & up_day,
        "new_high250": (f["breakout250"] > 0) & up_day,
        "limit_up": f["limit_up_streak"] >= 1,
        "limit_down": f["limit_down_streak"] >= 1,
        "value_drop": (f["value_ratio20"] >= scr["value_spike_ratio"]) & (f["ret_1"] <= -scr["price_move"]),
    }, index=f.index)
    checks = safety_checks(f, settings, statuses)

    up = flags[UP_FLAGS].any(axis=1)
    down = flags[DOWN_FLAGS].any(axis=1)
    safe = is_safe(checks)
    group = np.select([up & safe, up, down], ["buy", "watch", "warn"], default="")

    out = pd.concat([f, flags, checks], axis=1).assign(group=group)
    out = out[out["group"] != ""].copy()
    buy = out["group"] == "buy"
    out["rank"] = np.nan
    out.loc[buy, "rank"] = (out.loc[buy].groupby("date")["value_ratio20"]
                            .rank(ascending=False, method="first"))
    out["_order"] = out["group"].map(GROUP_ORDER)
    out = out.sort_values(["date", "_order", "rank", "value_ratio20"],
                          ascending=[True, True, True, False]).drop(columns="_order")
    return out.reset_index(drop=True)


def scan(features: pd.DataFrame, date, settings: dict,
         statuses: pd.Series | None = None) -> pd.DataFrame:
    """Kết quả lọc của một ngày."""
    date = pd.Timestamp(date)
    return scan_frame(features[features["date"] == date], settings, statuses)


def new_listings(prices: dict[str, pd.DataFrame], date, min_sessions: int) -> pd.DataFrame:
    """Mã có giao dịch ngày `date` và mới có dưới min_sessions phiên tính đến ngày đó.

    Những mã này chưa có trong bảng đặc trưng (cần khoảng 50 phiên khởi động) nên đọc từ giá gốc.
    Cột: date, symbol, close, ret_1, ret_since_listing, listed_sessions, first_date, value.
    """
    date = pd.Timestamp(date)
    rows = []
    for symbol, df in prices.items():
        df = df[df["date"] <= date].sort_values("date")
        if df.empty or df["date"].iloc[-1] != date or len(df) >= min_sessions:
            continue
        close = df["close"]
        rows.append({
            "date": date, "symbol": symbol, "close": close.iloc[-1],
            "ret_1": close.iloc[-1] / close.iloc[-2] - 1 if len(df) > 1 else np.nan,
            "ret_since_listing": close.iloc[-1] / close.iloc[0] - 1,
            "listed_sessions": len(df), "first_date": df["date"].iloc[0],
            "value": close.iloc[-1] * PRICE_UNIT * df["volume"].iloc[-1],
        })
    cols = ["date", "symbol", "close", "ret_1", "ret_since_listing", "listed_sessions", "first_date", "value"]
    return pd.DataFrame(rows, columns=cols).sort_values("value", ascending=False).reset_index(drop=True)


def _money(value: float) -> str:
    return f"{value / 1e9:.1f} tỷ" if value >= 1e9 else f"{value / 1e6:.0f} triệu"


def explain(row: pd.Series, settings: dict) -> str:
    """Mô tả ngắn bằng tiếng Việt vì sao mã được gắn nhóm này.

    Lý do chưa đạt an toàn chỉ in cho nhóm watch; nhóm warn chỉ để cảnh báo nên không cần.
    """
    cap, uni = settings["capital"], settings["universe"]
    parts = []
    if row.get("value_spike") or row.get("value_drop"):
        parts.append(f"GTGD gấp {row['value_ratio20']:.1f} lần TB20")
    parts.append(f"{row['ret_1']:+.1%}")
    if row.get("new_high250"):
        parts.append("vượt đỉnh 1 năm")
    elif row.get("new_high20"):
        parts.append("vượt đỉnh 20 phiên")
    if row.get("limit_up"):
        parts.append(f"tăng trần {int(row['limit_up_streak'])} phiên liền")
    if row.get("limit_down"):
        parts.append(f"giảm sàn {int(row['limit_down_streak'])} phiên liền")

    text = ", ".join(parts)
    if row.get("group") == "warn":
        return text

    reasons = []
    if not row.get("ok_liquidity", True):
        reasons.append(f"thanh khoản {_money(row['avg_value20'])}/phiên "
                       f"< {_money(uni['min_avg_value_20d'])}")
    if not row.get("ok_price", True):
        lot = row["close"] * PRICE_UNIT * cap["lot_size"]
        reasons.append(f"{cap['lot_size']} cp = {lot / 1e6:.2f} triệu > vốn {cap['amount'] / 1e6:g} triệu")
    if not row.get("ok_listed", True):
        reasons.append(f"mới {int(row['listed_sessions'])} phiên")
    if not row.get("ok_status", True):
        reasons.append(f"trạng thái {row.get('status')}")
    if not row.get("ok_excluded", True):
        reasons.append("bị loại tay")
    return f"{text} | chưa đạt: {'; '.join(reasons)}" if reasons else text


def _load_new_listing_prices(features: pd.DataFrame, date: pd.Timestamp, symbols: list[str],
                             min_sessions: int) -> dict:
    """Giá gốc của các mã có thể là mới niêm yết: không có dòng đặc trưng ngày đó, hoặc có nhưng còn non."""
    day = features[features["date"] == date]
    seasoned = set(day.loc[day["listed_sessions"] >= min_sessions, "symbol"])
    raw = get_path("raw")
    return {s: pd.read_parquet(raw / f"{s}.parquet") for s in symbols
            if s not in seasoned and (raw / f"{s}.parquet").exists()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Lọc mã đột biến cho một phiên")
    parser.add_argument("--date", help="YYYY-MM-DD, mặc định phiên mới nhất")
    parser.add_argument("--limit", type=int, default=15, help="số mã tối đa in ra mỗi nhóm")
    args = parser.parse_args()

    s = get_settings()
    features = pd.read_parquet(get_path("processed") / "features.parquet")
    latest = features["date"].max()
    date = pd.Timestamp(args.date) if args.date else latest
    if date not in set(features["date"]):
        raise SystemExit(f"Không có dữ liệu đặc trưng ngày {date:%Y-%m-%d}")

    uni = load_universe()
    live = date == latest and uni is not None
    statuses = uni.set_index("symbol")["status"] if live else None
    result = scan(features, date, s, statuses)

    print(f"Phiên {date:%Y-%m-%d}" + ("" if live else " (không áp trạng thái giao dịch: chỉ có ảnh chụp hiện tại)"))
    if "index_close_ma50" in features:
        day = features[features["date"] == date].iloc[0]
        trend = "trên" if day["index_close_ma50"] > 0 else "dưới"
        print(f"VN-Index {trend} MA50 ({day['index_close_ma50']:+.1%}), "
              f"{day['breadth_ma20']:.0%} số mã trên MA20")

    titles = {"buy": "Ứng viên mua", "watch": "Theo dõi (đột biến nhưng chưa đạt an toàn)",
              "warn": "Cảnh báo giảm"}
    for group, title in titles.items():
        rows = result[result["group"] == group]
        print(f"\n{title}: {len(rows)} mã")
        for _, r in rows.head(args.limit).iterrows():
            print(f"  {r['symbol']:<5} {r['close']:>7.2f}  {explain(r, s)}")
        if len(rows) > args.limit:
            print(f"  ... và {len(rows) - args.limit} mã khác")

    if uni is not None:
        min_sessions = s["universe"]["min_listed_sessions"]
        fresh = new_listings(_load_new_listing_prices(features, date, list(uni["symbol"]), min_sessions),
                             date, min_sessions)
        print(f"\nMới niêm yết (dưới {s['universe']['min_listed_sessions']} phiên): {len(fresh)} mã")
        for _, r in fresh.head(args.limit).iterrows():
            print(f"  {r['symbol']:<5} {r['close']:>7.2f}  phiên thứ {r['listed_sessions']} "
                  f"(từ {r['first_date']:%Y-%m-%d}), {r['ret_since_listing']:+.1%} từ phiên đầu")


if __name__ == "__main__":
    main()
