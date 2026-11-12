"""Bài 4.2: Mã nào thiếu nhiều phiên so với lịch VN-Index, và vì sao phải điền phiên trước khi tính đặc trưng.

Chạy: .venv\\Scripts\\python.exe docs\\handbook\\exercises\\bt04_phien_thieu.py
"""
import _setup  # noqa: F401
from pathlib import Path

import pandas as pd

calendar = pd.DatetimeIndex(pd.read_parquet("data/raw/VNINDEX.parquet")["date"])
rows = []
for f in sorted(Path("data/raw").glob("*.parquet")):
    if f.stem in {"VNINDEX", "VN30"}:
        continue
    d = pd.read_parquet(f, columns=["date", "close", "volume"])
    span = calendar[(calendar >= d["date"].min()) & (calendar <= d["date"].max())]
    traded = d.loc[d["volume"] > 0, "date"]
    rows.append({"symbol": f.stem, "sessions": len(span), "missing": 1 - traded.isin(span).sum() / len(span)})
table = pd.DataFrame(rows).sort_values("missing", ascending=False)

print(f"Trung vị tỷ lệ phiên thiếu: {table['missing'].median():.1%}")
print(f"Số mã thiếu trên 20% số phiên: {(table['missing'] > 0.2).sum()}/{len(table)}")
print(table.head(8).to_string(index=False, formatters={"missing": "{:.0%}".format}))

# Minh hoạ: giá trị giao dịch TB 20 phiên của mã thiếu nhiều phiên, tính sai (20 dòng gần nhất) và đúng (20 phiên lịch).
def recent(symbol: str) -> tuple[pd.Series, pd.Series]:
    """(20 dòng có giao dịch gần nhất, 20 phiên lịch gần nhất với phiên không giao dịch = 0)."""
    d = pd.read_parquet(f"data/raw/{symbol}.parquet").set_index("date")
    value = d["close"] * 1000 * d["volume"]
    cal20 = calendar[calendar <= d.index.max()][-20:]
    return value[d["volume"] > 0].tail(20), value.reindex(cal20).fillna(0)


# Chọn mã thiếu nhiều phiên mà 20 phiên gần nhất chỉ có 4–8 phiên có giao dịch.
sym = next(x for x in table["symbol"] if 4 <= (recent(x)[1] > 0).sum() <= 8)
last20_rows, filled = recent(sym)
print(f"\n{sym}: chỉ có {int((filled > 0).sum())}/20 phiên gần nhất có giao dịch")
print(f"  TB 20 dòng có giao dịch (sai): {last20_rows.mean() / 1e6:,.0f} triệu đồng/phiên")
print(f"  TB 20 phiên theo lịch (đúng):  {filled.mean() / 1e6:,.0f} triệu đồng/phiên")
