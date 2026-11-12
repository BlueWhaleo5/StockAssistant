"""Sao lưu SQLite mỗi ngày (giữ KEEP bản gần nhất) và kiểm tra tính toàn vẹn.

Dùng API backup của sqlite3 nên an toàn kể cả khi dashboard đang mở cơ sở dữ liệu.
Khôi phục: tắt dashboard, chép một file trong data/backups/ đè lên data/stock.db.

Chạy tay: python -m src.storage.backup
"""
from __future__ import annotations

import sqlite3

import pandas as pd

from src.config import get_path
from src.utils.logging import get_logger

log = get_logger(__name__)
KEEP = 30


def integrity_ok(path) -> bool:
    with sqlite3.connect(path) as conn:
        return conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def backup(keep: int = KEEP) -> str:
    db = get_path("database")
    folder = db.parent / "backups"
    folder.mkdir(exist_ok=True)
    target = folder / f"stock_{pd.Timestamp.now():%Y%m%d_%H%M%S}.db"
    src = sqlite3.connect(db)
    try:
        if src.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError(f"{db.name} hỏng (integrity_check), không sao lưu đè lên bản tốt – hãy khôi phục từ {folder}")
        dst = sqlite3.connect(target)
        with dst:
            src.backup(dst)
        dst.close()
    finally:
        src.close()
    old = sorted(folder.glob("stock_*.db"))[:-keep]
    for f in old:
        f.unlink()
    log.info("Đã sao lưu %s (giữ %d bản)", target.name, keep)
    return target.name


if __name__ == "__main__":
    print(backup())
