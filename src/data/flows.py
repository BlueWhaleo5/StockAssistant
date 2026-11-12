"""P1: dòng tiền khối ngoại và các số liệu phiên khác từ VCI IQ (iq.vietcap.com.vn).

Mỗi phiên: giá trị mua/bán của khối ngoại (khớp lệnh + thoả thuận), room còn lại, tỉ lệ sở hữu, số cổ phiếu
lưu hành, vốn hoá, giá trị thoả thuận, tổng khối lượng đặt mua/bán và dư mua/dư bán cuối phiên.
Lịch sử dài (FPT từ ~2006) và có cả mã đã huỷ niêm yết. Số liệu khối ngoại khớp CafeF (FPT 11/11/2026: mua
85,48 tỷ cả hai nguồn). Tự doanh: CafeF chỉ có ~1 năm nên không dùng được cho nghiên cứu.

Số liệu được công bố sau khi đóng cửa, nên dùng cho tín hiệu ngày t (mua ở giá mở cửa t+1) là hợp lệ.

python -m src.data.flows fetch [--workers 4] [--force]   tải mọi mã của tập nghiên cứu "full" vào data/flows/
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from src.config import ROOT, get_path, get_settings
from src.data.sources import vci
from src.data.sources._http import SourceError, request_json
from src.utils.logging import get_logger
from src.utils.safety import check_symbol

log = get_logger(__name__)
URL = "https://iq.vietcap.com.vn/api/iq-insight-service/v1/company/{}/price-history"
PAGE = 1000                     # nguồn trả tối đa 1000 phiên mỗi trang, mới nhất trước
WARMUP_DAYS = 200               # tải sớm hơn ngày bắt đầu để có cửa sổ trượt
MAX_BAD_ROOM_SHARE = 0.01       # quá 1% số phiên có sở hữu/room vô lý thì coi cả mã là lỗi
FIELDS = {                      # tên nguồn → tên cột
    "foreignBuyValueTotal": "f_buy", "foreignSellValueTotal": "f_sell",
    "foreignBuyValueDeal": "f_buy_deal", "foreignSellValueDeal": "f_sell_deal",
    "foreignCurrentRoom": "f_room", "foreignTotalRoom": "f_room_total",
    "foreignOwnedPercentage": "f_own_pct", "totalShares": "shares", "marketCap": "mcap",
    "totalValue": "value", "totalDealValue": "deal_value",
    "totalBuyTradeVolume": "buy_orders", "totalSellTradeVolume": "sell_orders",
    "totalBuyUnmatchedVolume": "buy_unmatched", "totalSellUnmatchedVolume": "sell_unmatched",
}
COLUMNS = ["date", *FIELDS.values()]


def flows_dir() -> Path:
    p = ROOT / "data" / "flows"
    p.mkdir(parents=True, exist_ok=True)
    return p


def parse(content: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(content)
    if df.empty:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.DataFrame({"date": pd.to_datetime(df["tradingDate"].str[:10], errors="coerce")})
    for src, dst in FIELDS.items():
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src in df else float("nan")
    return out


def sanity(df: pd.DataFrame, symbol: str, today: pd.Timestamp) -> pd.DataFrame:
    """Chặn dữ liệu vô lý; bỏ dòng trùng ngày (giữ bản đầu = mới nhất của nguồn)."""
    if df["date"].isna().any() or (df["date"] > today + pd.Timedelta(days=1)).any():
        raise SourceError(f"VCI IQ: {symbol} có ngày thiếu hoặc ở tương lai")
    money = ["f_buy", "f_sell", "f_buy_deal", "f_sell_deal", "value", "deal_value", "mcap", "shares"]
    if (df[money] < 0).any().any():
        raise SourceError(f"VCI IQ: {symbol} có giá trị âm")
    own = df["f_own_pct"]
    bad = (own < 0) | (own > 1.0001) | (df["f_room"] > df["f_room_total"])
    if bad.mean() > MAX_BAD_ROOM_SHARE:
        raise SourceError(f"VCI IQ: {symbol} có {bad.sum()} phiên tỉ lệ sở hữu/room vô lý")
    if bad.any():                    # vài phiên lỗi lẻ tẻ (gặp ở 2018): bỏ giá trị, giữ phần còn lại của mã
        log.warning("%s: bỏ số liệu sở hữu/room của %d phiên vô lý", symbol, bad.sum())
        df = df.copy()
        df.loc[bad, ["f_own_pct", "f_room", "f_room_total"]] = float("nan")
    return df.drop_duplicates("date").sort_values("date").reset_index(drop=True)


def fetch_symbol(symbol: str, start) -> pd.DataFrame:
    symbol = check_symbol(symbol)
    start = pd.Timestamp(start) - pd.Timedelta(days=WARMUP_DAYS)
    parts, page = [], 0
    while True:
        payload = request_json("GET", URL.format(symbol), vci._headers(),
                               params={"timeFrame": "ONE_DAY", "page": page, "size": PAGE})
        data = (payload or {}).get("data") or {}
        df = parse(data.get("content") or [])
        parts.append(df)
        page += 1
        if df.empty or df["date"].min() < start or page >= int(data.get("totalPages") or 0):
            break
    out = pd.concat(parts, ignore_index=True)
    out = out[out["date"].isna() | (out["date"] >= start)]
    today = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()
    return sanity(out, symbol, today)


def research_symbols() -> list[str]:
    """Mã của tập nghiên cứu full: mã hiện tại có trong features + mã đã rời HOSE."""
    feats = pd.read_parquet(get_path("processed") / "features.parquet", columns=["symbol"])
    syms = set(feats["symbol"].unique())
    members = ROOT / "data" / "hose_membership.parquet"
    if members.exists():
        syms |= set(pd.read_parquet(members, columns=["symbol"])["symbol"])
    return sorted(syms)


def fetch(symbols: list[str], workers: int = 4, force: bool = False) -> pd.DataFrame:
    start = get_settings()["market"]["start_date"]
    todo = [x for x in symbols if force or not (flows_dir() / f"{x}.parquet").exists()]
    log.info("Tải dòng tiền %d/%d mã vào %s", len(todo), len(symbols), flows_dir())

    def one(sym):
        try:
            df = fetch_symbol(sym, start)
        except Exception as exc:  # noqa: BLE001 - một mã lỗi không dừng cả lượt
            return {"symbol": sym, "rows": 0, "error": f"{type(exc).__name__}: {exc}"[:200]}
        if len(df):
            df.to_parquet(flows_dir() / f"{sym}.parquet", index=False)
        return {"symbol": sym, "rows": len(df), "first": df["date"].min() if len(df) else pd.NaT, "error": None}

    rows, t0 = [], time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, f in enumerate(as_completed([pool.submit(one, s) for s in todo]), 1):
            rows.append(f.result())
            if i % 100 == 0:
                log.info("Đã tải %d/%d mã (%.0f giây)", i, len(todo), time.monotonic() - t0)
    out = pd.DataFrame(rows, columns=["symbol", "rows", "first", "error"])
    log.info("Xong: %d mã có dữ liệu, %d mã lỗi", (out["rows"] > 0).sum(), out["error"].notna().sum())
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Tải dòng tiền khối ngoại (VCI IQ)")
    parser.add_argument("action", choices=["fetch"])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    out = fetch(research_symbols(), args.workers, args.force)
    bad = out[out["error"].notna()]
    print(bad.to_string() if len(bad) else "Không mã nào lỗi")
    print(f"Phiên đầu tiên (trung vị): {out['first'].median()}")


if __name__ == "__main__":
    main()
