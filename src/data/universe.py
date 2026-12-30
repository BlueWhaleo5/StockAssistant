"""Giai đoạn 2.5: danh sách mã cổ phiếu theo dõi (universe).

Lấy từ VCI mọi cổ phiếu đang niêm yết trên sàn settings['universe']['exchange'], kèm
trạng thái giao dịch hiện tại. Ảnh chụp lưu ở data/universe.parquet và chỉ được chụp
lại sau universe.refresh_days ngày.

Hạn chế:
- Trạng thái (cảnh báo, kiểm soát...) chỉ là hiện tại, không có lịch sử, nên chỉ dùng
  cho gợi ý hằng ngày, không dùng để lọc trong backtest.
- Danh sách chỉ gồm mã đang niêm yết, nên backtest có sai lệch sống sót.
- Mã chuyển sàn (ví dụ từ UPCoM lên HOSE) có lịch sử giá ở sàn cũ với biên độ khác.

Chạy: python -m src.data.universe           (chụp lại nếu ảnh cũ quá hạn)
      python -m src.data.universe --force   (luôn chụp lại)
Đầu ra: data/universe.parquet, cột xem COLUMNS.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.config import get_path, get_settings
from src.data.sources import vci
from src.data.sources._http import SourceError
from src.utils.logging import get_logger
from src.utils.safety import is_valid_symbol

log = get_logger(__name__)

BOARDS = {"HOSE": "HSX", "HNX": "HNX", "UPCOM": "UPCOM"}
STATUS = {
    "TRADING_ACTIVATED": "normal",
    "TRADING_FINANCIAL_REPORT_ACTIVATED": "warning",         # cảnh báo do báo cáo tài chính
    "TRADING_INFORMATION_DISCLOSURE_ACTIVATED": "warning",   # cảnh báo do công bố thông tin
    "TRADING_OTHER_VIOLATIONS_ACTIVATED": "warning",         # cảnh báo do vi phạm khác
    "TRADING_CONTROL_ACTIVATED": "control",                  # diện kiểm soát
    "TRADING_RESTRICTION_ACTIVATED": "restricted",           # hạn chế giao dịch
    "TRADING_SUSPENSION": "suspended",                       # tạm ngừng giao dịch
    "TRADING_EXCEPTIONAL_PRICE_LIMIT_ACTIVATED": "special_limit",  # biên độ đặc biệt: mới niêm yết, giao dịch lại
}
COLUMNS = ["symbol", "exchange", "name", "short_name", "icb_code2", "listed_shares",
           "trading_status", "status", "snapshot_date"]
MIN_KEEP_RATIO = 0.8   # ảnh mới ít hơn 80% số mã của ảnh cũ thì nghi nguồn lỗi, giữ ảnh cũ


def universe_file() -> Path:
    return get_path("universe")


def _today() -> pd.Timestamp:
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()


def classify_status(raw) -> str:
    return STATUS.get(raw, "unknown") if isinstance(raw, str) else "unknown"


def build(exchange: str, today: pd.Timestamp | None = None) -> pd.DataFrame:
    """Gọi VCI, trả về ảnh chụp danh sách mã. Ném SourceError nếu nguồn lỗi hoặc dữ liệu bất thường."""
    exchange = exchange.upper()
    listing = vci.list_symbols()
    if listing.empty or not {"symbol", "board", "type"} <= set(listing.columns):
        raise SourceError("VCI: danh sách mã rỗng hoặc sai định dạng")
    stocks = listing[(listing["board"] == BOARDS[exchange]) & (listing["type"] == "STOCK")]
    bad = stocks.loc[~stocks["symbol"].map(is_valid_symbol), "symbol"]
    if not bad.empty:
        log.warning("Bỏ %d mã có ký tự lạ từ nguồn: %s", len(bad), ", ".join(map(repr, bad.head(10))))
        stocks = stocks[stocks["symbol"].map(is_valid_symbol)]
    if stocks.empty:
        raise SourceError(f"VCI: không có cổ phiếu nào trên {exchange}")

    stocks = stocks.reindex(columns=["symbol", "organName", "organShortName", "icbCode2"])
    info = vci.listing_info(sorted(stocks["symbol"])).reindex(
        columns=["symbol", "tradingStatus", "listedShare"])
    df = stocks.merge(info.drop_duplicates("symbol"), on="symbol", how="left")

    out = pd.DataFrame({
        "symbol": df["symbol"].str.upper(),
        "exchange": exchange,
        "name": df["organName"],
        "short_name": df["organShortName"],
        "icb_code2": df["icbCode2"],
        "listed_shares": pd.to_numeric(df["listedShare"], errors="coerce"),
        "trading_status": df["tradingStatus"],
        "status": df["tradingStatus"].map(classify_status),
        "snapshot_date": today if today is not None else _today(),
    })
    out["snapshot_date"] = out["snapshot_date"].astype("datetime64[ns]")
    unknown = out.loc[out["status"] == "unknown", ["symbol", "trading_status"]]
    if not unknown.empty:
        log.warning("Trạng thái chưa biết, coi như không gợi ý mua: %s",
                    ", ".join(f"{r.symbol}={r.trading_status}" for r in unknown.itertuples()))
    return out.sort_values("symbol").reset_index(drop=True)[COLUMNS]


def load() -> pd.DataFrame | None:
    path = universe_file()
    return pd.read_parquet(path) if path.exists() else None


def as_of(date: pd.Timestamp) -> pd.DataFrame | None:
    current = load()
    if current is not None and current["snapshot_date"].max() <= date:
        return current
    archive = universe_file().parent / "universe_history"
    candidates = [p for p in archive.glob("*.parquet") if p.stem <= f"{date:%Y-%m-%d}"]
    return pd.read_parquet(max(candidates)) if candidates else None


def diff(old: pd.DataFrame, new: pd.DataFrame) -> list[str]:
    """Mô tả thay đổi giữa hai ảnh: mã thêm, mã bớt, mã đổi trạng thái."""
    msgs = []
    added = sorted(set(new["symbol"]) - set(old["symbol"]))
    removed = sorted(set(old["symbol"]) - set(new["symbol"]))
    if added:
        msgs.append(f"Mã mới: {', '.join(added)}")
    if removed:
        msgs.append(f"Mã rời danh sách: {', '.join(removed)}")
    both = old.merge(new, on="symbol", suffixes=("_old", "_new"))
    changed = both[both["status_old"] != both["status_new"]]
    if not changed.empty:
        msgs.append("Đổi trạng thái: " + ", ".join(
            f"{r.symbol} {r.status_old}→{r.status_new}" for r in changed.itertuples()))
    return msgs


def refresh(force: bool = False) -> pd.DataFrame:
    """Trả về ảnh chụp còn hạn, hoặc chụp lại. Nguồn lỗi thì dùng ảnh cũ nếu có."""
    cfg = get_settings()["universe"]
    old = load()
    today = _today()
    if old is not None and not force:
        taken = pd.Timestamp(old["snapshot_date"].max())
        if (today - taken).days < cfg["refresh_days"]:
            log.info("Dùng danh sách mã chụp ngày %s (%d mã)", f"{taken:%Y-%m-%d}", len(old))
            return old

    try:
        new = build(cfg["exchange"], today)
    except SourceError as exc:
        if old is None:
            raise
        log.warning("Không chụp lại được danh sách mã (%s), dùng ảnh cũ", exc)
        return old

    if old is not None:
        if len(new) < MIN_KEEP_RATIO * len(old):
            log.warning("Ảnh mới chỉ có %d mã so với %d của ảnh cũ, nghi nguồn lỗi, giữ ảnh cũ",
                        len(new), len(old))
            return old
        for msg in diff(old, new):
            log.info(msg)
    for snap in (old, new):
        if snap is not None:
            archive = universe_file().parent / "universe_history"
            archive.mkdir(exist_ok=True)
            day = pd.Timestamp(snap["snapshot_date"].max())
            dest = archive / f"{day:%Y-%m-%d}.parquet"
            if not dest.exists():
                snap.to_parquet(dest, index=False)
    new.to_parquet(universe_file(), index=False)
    log.info("Đã lưu danh sách %s: %d mã (%s)", cfg["exchange"], len(new),
             ", ".join(f"{k} {v}" for k, v in new["status"].value_counts().items()))
    return new


def tracked_symbols() -> list[str]:
    """Mã cần tải giá: danh sách theo dõi, nhóm đối chứng, rồi chỉ số ở cuối.

    Chưa có ảnh chụp thì chỉ có nhóm đối chứng và chỉ số.
    """
    settings = get_settings()
    market = settings["market"]
    uni = load()
    stocks = set(market["symbols"]) | (set(uni["symbol"]) if uni is not None else set())
    timing = settings.get("timing") or {}
    extra = [s for s in [timing.get("vehicle"), timing.get("target")] if s and s not in stocks]
    return sorted(stocks) + extra + [market["index"]]


def main() -> None:
    parser = argparse.ArgumentParser(description="Cập nhật danh sách mã theo dõi")
    parser.add_argument("--force", action="store_true", help="luôn chụp lại, bỏ qua refresh_days")
    args = parser.parse_args()

    uni = refresh(force=args.force)
    print(f"\n{len(uni)} mã, chụp ngày {pd.Timestamp(uni['snapshot_date'].max()):%Y-%m-%d}")
    for status, group in uni.groupby("status"):
        names = "" if status == "normal" else ": " + ", ".join(group["symbol"])
        print(f"  {status}: {len(group)}{names}")


if __name__ == "__main__":
    main()
