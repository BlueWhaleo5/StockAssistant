"""Các truy vấn SQL có tên (src/storage/sql/*.sql) chạy trên data/stock.db.

Mỗi truy vấn là một file .sql có chú thích giải thích kỹ thuật. Dùng:

    from src.storage.db import connect
    from src.storage.queries import run
    with connect() as conn:
        df = run("live_ic", conn, min_names=10)

python -m src.storage.queries <tên> [tham số dạng khoá=giá_trị ...]    in kết quả của một truy vấn
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pandas as pd

from src.utils.console import utf8_stdout

SQL_DIR = Path(__file__).parent / "sql"
DEFAULTS = {"live_ic": {"min_names": 10}, "equity_weekly": {"start_capital": 10_000_000}, "run_streaks": {}}


def names() -> list[str]:
    return sorted(p.stem for p in SQL_DIR.glob("*.sql"))


def run(name: str, conn: sqlite3.Connection, **params) -> pd.DataFrame:
    """Chạy truy vấn `name`. Tham số thiếu lấy từ DEFAULTS; tên truy vấn phải là file có sẵn (không nhận đường dẫn)."""
    if name not in names():
        raise ValueError(f"Không có truy vấn {name!r}. Có: {', '.join(names())}")
    sql = (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8")
    return pd.read_sql(sql, conn, params={**DEFAULTS.get(name, {}), **params})


def main() -> None:
    utf8_stdout()
    if len(sys.argv) < 2 or sys.argv[1] not in names():
        sys.exit("Dùng: python -m src.storage.queries <" + "|".join(names()) + "> [khoá=giá_trị ...]")
    params = {k: float(v) if v.replace(".", "", 1).isdigit() else v
              for k, v in (a.split("=", 1) for a in sys.argv[2:])}
    from src.storage.db import connect, init_db

    init_db()
    with connect() as conn:
        out = run(sys.argv[1], conn, **params)
    print(out.to_string(index=False) if len(out) else "(không có dòng nào)")


if __name__ == "__main__":
    main()
