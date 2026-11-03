"""Pipeline hằng ngày (Task Scheduler gọi qua scripts/run_daily.ps1, sau 15h các ngày giao dịch).

Thứ tự: danh sách mã (mỗi tuần) → tải giá → đặc trưng → dữ liệu nghiên cứu (yếu tố) → tiền ảo → báo cáo.
Không có phiên mới (cuối tuần, nghỉ lễ, đã chạy rồi) thì ghi runs = skipped. Lỗi thì ghi runs = failed và
gửi Telegram (nếu đã cấu hình .env).

Chạy: python daily_run.py
"""
from __future__ import annotations

import time
import traceback

import pandas as pd

from src.config import get_path, get_settings
from src.data import universe
from src.data.fetch import update_many
from src.features import build
from src.notify import telegram
from src.paper import live
from src.research.run import build_dataset, load_inputs
from src.storage.db import connect, init_db
from src.utils.logging import get_logger

log = get_logger("daily_run")
MAX_FAILED_SHARE = 0.1     # quá 10% số mã tải lỗi thì dừng, không giao dịch ảo trên dữ liệu thiếu


def _now() -> str:
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds")


def main() -> None:
    init_db()
    with connect() as conn:
        run_id = conn.execute("INSERT INTO runs (started_at, status) VALUES (?, 'running')", (_now(),)).lastrowid
    status, message = "failed", ""
    started = time.monotonic()
    try:
        s = get_settings()
        universe.refresh()
        symbols = universe.tracked_symbols()
        failed = update_many(symbols)
        if len(failed) > MAX_FAILED_SHARE * len(symbols):
            raise RuntimeError(f"{len(failed)}/{len(symbols)} mã tải lỗi: {', '.join(failed[:20])}")
        build.main()
        data = build_dataset(load_inputs(s), s)
        data.to_parquet(get_path("processed") / "research.parquet", index=False)
        text = live.daily()
        if text is None:
            status, message = "skipped", "không có phiên mới"
        else:
            status, message = "success", text.splitlines()[0]
            print(text)
            telegram.send(text)
        if failed:
            message += f" | mã lỗi: {', '.join(failed)}"
    except BaseException as exc:  # noqa: BLE001 - ghi lại mọi lỗi kể cả SystemExit
        message = f"{type(exc).__name__}: {exc}"
        log.error("Pipeline lỗi: %s\n%s", message, traceback.format_exc())
        telegram.send(f"StockAssistant: pipeline lỗi – {message}")
    finally:
        message += f" ({time.monotonic() - started:.0f} giây)"
        with connect() as conn:
            conn.execute("UPDATE runs SET finished_at = ?, status = ?, message = ? WHERE id = ?",
                         (_now(), status, message[:2000], run_id))
        log.info("Kết thúc: %s – %s", status, message)
    if status == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
