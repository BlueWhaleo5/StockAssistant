"""P2: báo cáo tài chính quý kèm ngày công bố, từ VCI IQ (iq.vietcap.com.vn).

Mỗi quý: lợi nhuận sau thuế của cổ đông công ty mẹ (isa22), doanh thu thuần (isa3), lợi nhuận gộp (isa5),
vốn chủ sở hữu (bsa78), tổng tài sản (bsa53). Các trường này dùng chung cho doanh nghiệp thường, ngân hàng,
chứng khoán và bảo hiểm (ngân hàng không có isa3/isa5).

Đúng thời điểm: dùng publicDate (ngày công bố bản số liệu đang lưu). Với quý 2, nguồn còn có createDate sớm hơn
(bản quý chưa soát xét, cuối tháng 7) nhưng số liệu lưu là bản soát xét giữa năm công bố sau; dùng publicDate để
không dùng số liệu đã sửa trước khi nó được công bố. Độ trễ trung vị ~30 ngày sau cuối quý.
Quý thiếu publicDate: coi như công bố sau MISSING_LAG_DAYS ngày (thận trọng).

python -m src.data.fundamentals fetch [--workers 4] [--force]   tải về data/fundamentals/
"""
from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from src.config import ROOT
from src.data.flows import research_symbols
from src.data.sources import vci
from src.data.sources._http import SourceError, request_json
from src.utils.logging import get_logger
from src.utils.safety import check_symbol

log = get_logger(__name__)
URL = "https://iq.vietcap.com.vn/api/iq-insight-service/v1/company/{}/financial-statement"
FIELDS = {"INCOME_STATEMENT": {"isa22": "ni", "isa3": "revenue", "isa5": "gross_profit"},
          "BALANCE_SHEET": {"bsa78": "equity", "bsa53": "assets"}}
COLUMNS = ["year", "quarter", "end", "public_date", "lag_assumed", "ni", "revenue", "gross_profit", "equity", "assets"]
MISSING_LAG_DAYS = 90


def fund_dir() -> Path:
    p = ROOT / "data" / "fundamentals"
    p.mkdir(parents=True, exist_ok=True)
    return p


def parse_section(quarters: list[dict], fields: dict[str, str]) -> pd.DataFrame:
    df = pd.DataFrame(quarters)
    if df.empty:
        return pd.DataFrame(columns=["year", "quarter", "public_date", *fields.values()])
    df = df[df["lengthReport"].between(1, 4)]
    out = pd.DataFrame({"year": df["yearReport"].astype(int), "quarter": df["lengthReport"].astype(int),
                        "public_date": pd.to_datetime(df.get("publicDate"), errors="coerce").dt.normalize()})
    for src, dst in fields.items():
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src in df else float("nan")
    return out.drop_duplicates(["year", "quarter"]).reset_index(drop=True)


def combine(income: pd.DataFrame, balance: pd.DataFrame, today: pd.Timestamp) -> pd.DataFrame:
    """Ghép báo cáo kết quả kinh doanh và cân đối kế toán theo quý; kiểm tra ngày công bố."""
    df = income.merge(balance, on=["year", "quarter"], how="outer", suffixes=("", "_bs"))
    # Never expose balance sheet figures before both statements have been released.
    dates = df[["public_date", "public_date_bs"]].apply(pd.to_datetime)
    df["public_date"] = dates.max(axis=1)
    df = df[df["public_date"].isna() | (df["public_date"] <= today)].copy()
    df["end"] = pd.PeriodIndex.from_fields(year=df["year"], quarter=df["quarter"], freq="Q").end_time.normalize()
    bad = df["public_date"].notna() & (df["public_date"] < df["end"])
    if bad.any():
        log.warning("Bỏ ngày công bố vô lý (trước cuối quý) của %d quý", bad.sum())
        df.loc[bad, "public_date"] = pd.NaT
    df["lag_assumed"] = df["public_date"].isna()
    df["public_date"] = df["public_date"].fillna(df["end"] + pd.Timedelta(days=MISSING_LAG_DAYS))
    df = df[df["public_date"] <= today]
    return df.sort_values(["year", "quarter"]).reset_index(drop=True)[COLUMNS]


def fetch_symbol(symbol: str) -> pd.DataFrame:
    symbol = check_symbol(symbol)
    parts = {}
    for section, fields in FIELDS.items():
        payload = request_json("GET", URL.format(symbol), vci._headers(), params={"section": section})
        parts[section] = parse_section(((payload or {}).get("data") or {}).get("quarters") or [], fields)
    today = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()
    return combine(parts["INCOME_STATEMENT"], parts["BALANCE_SHEET"], today)


def fetch(symbols: list[str], workers: int = 4, force: bool = False) -> pd.DataFrame:
    todo = [x for x in symbols if force or not (fund_dir() / f"{x}.parquet").exists()]
    log.info("Tải báo cáo tài chính %d/%d mã vào %s", len(todo), len(symbols), fund_dir())

    def one(sym):
        try:
            df = fetch_symbol(sym)
        except (SourceError, ValueError, KeyError) as exc:
            return {"symbol": sym, "quarters": 0, "assumed": 0, "error": f"{type(exc).__name__}: {exc}"[:200]}
        if len(df):
            df.to_parquet(fund_dir() / f"{sym}.parquet", index=False)
        return {"symbol": sym, "quarters": len(df), "assumed": int(df["lag_assumed"].sum()), "error": None}

    rows, t0 = [], time.monotonic()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, f in enumerate(as_completed([pool.submit(one, s) for s in todo]), 1):
            rows.append(f.result())
            if i % 100 == 0:
                log.info("Đã tải %d/%d mã (%.0f giây)", i, len(todo), time.monotonic() - t0)
    out = pd.DataFrame(rows, columns=["symbol", "quarters", "assumed", "error"])
    log.info("Xong: %d mã có dữ liệu, %d mã lỗi, %d quý phải giả định ngày công bố", (out["quarters"] > 0).sum(),
             out["error"].notna().sum(), out["assumed"].sum())
    return out


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Tải báo cáo tài chính quý (VCI IQ)")
    parser.add_argument("action", choices=["fetch"])
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    out = fetch(research_symbols(), args.workers, args.force)
    bad = out[out["error"].notna()]
    print(bad.to_string() if len(bad) else "Không mã nào lỗi")
    print(f"Số quý trung vị mỗi mã: {out['quarters'].median():.0f}; quý phải giả định ngày công bố: {out['assumed'].sum()}")


if __name__ == "__main__":
    main()
