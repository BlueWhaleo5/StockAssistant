"""P3: mã từng niêm yết trên HOSE nhưng nay đã rời đi (huỷ niêm yết, hoặc bị chuyển sang UPCoM/HNX).

Danh sách mã hiện tại chỉ gồm mã còn ở HOSE, nên nghiên cứu bỏ sót đúng những mã tệ nhất (bị buộc huỷ
niêm yết vì thua lỗ, vi phạm công bố thông tin...): sai lệch sống sót. Module này bổ sung chúng.

Khó khăn: không nguồn nào cho lịch sử sàn của từng mã. VCI chỉ cho sàn cuối cùng (FLC, HAI, TGG từng ở HOSE
nhưng nay ghi UPCoM). Vì vậy suy ra sàn theo biên độ giá: HOSE ±7%/phiên, HNX ±10%, UPCoM ±15%.
Mỗi quý của một mã:
- có ≥ OVER_MIN phiên biến động > OVER (7,6%), không tính phiên đầu sau khi nghỉ dài: không phải HOSE;
- không phiên nào vượt OVER và có ≥ BAND_MIN phiên trong vùng chạm trần/sàn HOSE [BAND_LO, OVER]: HOSE;
- giá dưới 50.000đ mà ≥ 90% phiên đóng cửa tròn 100đ (bước giá HNX/UPCoM; HOSE dùng 10đ/50đ): không phải HOSE;
- còn lại: chưa rõ, lấy theo quý đã rõ gần nhất (đổi sàn hiếm khi xảy ra). Cả đời không quý nào rõ thì bỏ.
Sai số của cách suy luận này được đo trên mã có sàn đã biết (python -m src.data.former validate).

Nguồn: VCI (giữ lịch sử mã đã huỷ niêm yết đầy đủ hơn KBS), dự phòng KBS. VCI chèn phiên không giao dịch
sau khi mã bị ngừng giao dịch, nên bỏ các dòng khối lượng 0 (cùng quy ước với KBS: không có dòng = không giao dịch).

python -m src.data.former fetch [--workers 4] [--force]   tải về data/raw_former/
python -m src.data.former classify                        ghi data/hose_membership.parquet
python -m src.data.former validate                        đo sai số phân loại trên mã đã biết sàn
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import ROOT, get_path, get_settings
from src.data.fetch import fetch_history
from src.data.sources import vci
from src.utils.logging import get_logger
from src.utils.safety import check_symbol, is_valid_symbol

log = get_logger(__name__)
OVER = 0.076          # biến động một phiên vượt mức này thì không thể là HOSE (biên độ 7%, cộng sai số làm tròn)
BAND_LO = 0.06        # vùng chạm trần/sàn HOSE (bước giá làm tròn xuống nên thường 6,3–7%)
OVER_MIN = 2          # số phiên vượt OVER tối thiểu để kết luận không phải HOSE (1 phiên có thể là lỗi dữ liệu)
BAND_MIN = 2
RELIST_GAP = 20       # nghỉ ≥ 20 ngày làm việc rồi giao dịch lại: phiên đầu có biên độ đặc biệt, không tính
GRID_SHARE = 0.9      # ≥ 90% phiên đóng cửa tròn 100đ ...
GRID_MAX_PRICE = 50   # ... khi giá dưới 50.000đ (từ 50.000đ HOSE cũng dùng bước 100đ): không phải HOSE


def former_dir() -> Path:
    p = ROOT / "data" / "raw_former"
    p.mkdir(parents=True, exist_ok=True)
    return p


def membership_file() -> Path:
    return ROOT / "data" / "hose_membership.parquet"


# ------------------------------------------------------------------ tải dữ liệu

def candidates(listing: pd.DataFrame | None = None) -> list[str]:
    """Cổ phiếu VCI biết nhưng không ở HOSE hiện tại: đã huỷ niêm yết, hoặc đang ở UPCoM."""
    listing = vci.list_symbols() if listing is None else listing
    st = listing[(listing["type"] == "STOCK") & listing["board"].isin(["DELISTED", "UPCOM"])]
    return sorted(s for s in st["symbol"].unique() if is_valid_symbol(s))


def traded_only(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["volume"] > 0].reset_index(drop=True)


def _fetch_one(sym: str, start, end) -> dict:
    path = former_dir() / f"{check_symbol(sym)}.parquet"
    try:
        df = traded_only(fetch_history(sym, start, end, sources=["VCI", "KBS"]))
    except Exception as exc:  # noqa: BLE001 - một mã lỗi không dừng cả lượt
        return {"symbol": sym, "rows": 0, "error": f"{type(exc).__name__}: {exc}"[:200]}
    if not df.empty:
        df.to_parquet(path, index=False)
    return {"symbol": sym, "rows": len(df), "first": df["date"].min() if len(df) else pd.NaT,
            "last": df["date"].max() if len(df) else pd.NaT, "error": None}


def fetch(symbols: list[str], workers: int = 4, force: bool = False) -> pd.DataFrame:
    s = get_settings()
    start = s["market"]["start_date"]
    end = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()
    todo = [x for x in symbols if force or not (former_dir() / f"{x}.parquet").exists()]
    log.info("Tải %d/%d mã ngoài HOSE vào %s", len(todo), len(symbols), former_dir())
    rows, t0 = [], time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_fetch_one, sym, start, end) for sym in todo]
        for i, f in enumerate(as_completed(futures), 1):
            rows.append(f.result())
            if i % 100 == 0:
                log.info("Đã tải %d/%d mã (%.0f giây)", i, len(todo), time.monotonic() - t0)
    out = pd.DataFrame(rows, columns=["symbol", "rows", "first", "last", "error"])
    errors = out[out["error"].notna()]
    log.info("Xong: %d mã có dữ liệu, %d mã rỗng, %d mã lỗi", (out["rows"] > 0).sum(),
             ((out["rows"] == 0) & out["error"].isna()).sum(), len(errors))
    return out


# ------------------------------------------------------------------ suy ra sàn

def daily_moves(df: pd.DataFrame) -> pd.DataFrame:
    """|lợi nhuận| mỗi phiên có giao dịch, bỏ phiên đầu tiên và phiên đầu sau khi nghỉ ≥ RELIST_GAP ngày làm việc."""
    df = traded_only(df).sort_values("date")
    gap = np.r_[np.inf, np.busday_count(df["date"].values[:-1].astype("datetime64[D]"),
                                        df["date"].values[1:].astype("datetime64[D]"))]
    move = df["close"].pct_change().abs()
    return pd.DataFrame({"date": df["date"].values, "move": move.where(gap < RELIST_GAP).values}).dropna()


def quarter_labels(df: pd.DataFrame) -> pd.Series:
    """Nhãn từng quý có giao dịch: 'HOSE', 'OTHER' hoặc None (chưa rõ), trước khi lấp."""
    m = daily_moves(df)
    if m.empty:
        return pd.Series(dtype=object)
    q = m["date"].dt.to_period("Q")
    over = (m["move"] > OVER).groupby(q).sum()
    band = ((m["move"] >= BAND_LO) & (m["move"] <= OVER)).groupby(q).sum()
    lab = pd.Series(None, index=over.index, dtype=object)
    lab[over >= OVER_MIN] = "OTHER"
    lab[(over == 0) & (band >= BAND_MIN)] = "HOSE"
    # Bước giá: HOSE 10đ (giá < 10.000đ) và 50đ (10.000–49.950đ); HNX/UPCoM luôn 100đ. Giá chưa điều chỉnh
    # mà gần như mọi phiên tròn 100đ thì không thể là HOSE. (Giá đã điều chỉnh cổ tức thì lẻ ở mọi sàn, nên
    # chiều ngược lại không kết luận được.) Đo trên 4 quý gần nhất: 0,8% quý HOSE so với 59% quý UPCoM.
    t = traded_only(df)
    tq = t["date"].dt.to_period("Q")
    on_grid = (np.round(t["close"] * 1000) % 100 == 0).groupby(tq).mean().reindex(lab.index)
    price = t["close"].groupby(tq).median().reindex(lab.index)
    lab[(price < GRID_MAX_PRICE) & (on_grid >= GRID_SHARE)] = "OTHER"
    return lab


def fill_labels(lab: pd.Series) -> pd.Series:
    """Quý chưa rõ lấy nhãn của quý đã rõ gần nhất trước nó, nếu không có thì sau nó."""
    return lab.ffill().bfill()


def hose_periods(df: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Các khoảng [ngày đầu, ngày cuối] mã được coi là ở HOSE, theo ngày có giao dịch thật."""
    lab = fill_labels(quarter_labels(df))
    if lab.empty or lab.isna().all():
        return []
    dates = traded_only(df)["date"]
    is_hose = dates.dt.to_period("Q").map(lab).eq("HOSE").to_numpy()
    out, start, prev = [], None, None
    for d, h in zip(dates, is_hose):
        if h and start is None:
            start = d
        if not h and start is not None:
            out.append((start, prev))
            start = None
        prev = d
    if start is not None:
        out.append((start, prev))
    return out


def classify() -> pd.DataFrame:
    rows = []
    for path in sorted(former_dir().glob("*.parquet")):
        for a, b in hose_periods(pd.read_parquet(path)):
            rows.append({"symbol": path.stem, "start": a, "end": b})
    out = pd.DataFrame(rows, columns=["symbol", "start", "end"])
    out.to_parquet(membership_file(), index=False)
    log.info("%d mã từng ở HOSE (%d khoảng) → %s", out["symbol"].nunique(), len(out), membership_file())
    return out


# ------------------------------------------------------------------ đo sai số

def validate(listing: pd.DataFrame | None = None, quarters: int = 4) -> dict:
    """Sai số trên mã đã biết sàn, xét `quarters` quý gần nhất (giả định ít mã đổi sàn trong 1 năm):
    - mã HOSE hiện tại (data/raw): tỉ lệ quý bị gán OTHER là bỏ sót;
    - mã UPCoM hiện tại (data/raw_former): tỉ lệ quý bị gán HOSE là nhận nhầm."""
    listing = vci.list_symbols() if listing is None else listing
    st = listing[listing["type"] == "STOCK"]
    hose = set(st.loc[st["board"] == "HSX", "symbol"])
    upcom = set(st.loc[st["board"] == "UPCOM", "symbol"])
    last_q = pd.Timestamp.now().to_period("Q") - 1
    keep = pd.period_range(last_q - quarters + 1, last_q, freq="Q")

    def recent(path):
        lab = fill_labels(quarter_labels(pd.read_parquet(path)))
        return lab[lab.index.isin(keep)]

    res = {}
    for name, folder, group, wrong in [("HOSE hiện tại", get_path("raw"), hose, "OTHER"),
                                       ("UPCoM hiện tại", former_dir(), upcom, "HOSE")]:
        labs = [recent(p) for p in folder.glob("*.parquet") if p.stem in group]
        allq = pd.concat(labs) if labs else pd.Series(dtype=object)
        res[name] = {"mã": len(labs), "quý": len(allq), "nhầm": int((allq == wrong).sum()),
                     "chưa rõ": int(allq.isna().sum()),
                     "tỉ lệ nhầm": float((allq == wrong).mean()) if len(allq) else float("nan")}
    return res


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Mã từng ở HOSE đã rời sàn (P3: sai lệch sống sót)")
    parser.add_argument("action", choices=["fetch", "classify", "validate"])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true", help="tải lại cả mã đã có file")
    args = parser.parse_args()
    if args.action == "fetch":
        out = fetch(candidates(), args.workers, args.force)
        print(out[out["error"].notna()].to_string() if out["error"].notna().any() else "Không mã nào lỗi")
    elif args.action == "classify":
        out = classify()
        print(f"{out['symbol'].nunique()} mã từng ở HOSE, {len(out)} khoảng")
    else:
        for name, r in validate().items():
            print(f"{name}: {r}")


if __name__ == "__main__":
    main()
