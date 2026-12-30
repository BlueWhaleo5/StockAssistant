"""Pipeline hằng ngày (Task Scheduler gọi qua scripts/run_daily.ps1, sau 15h các ngày giao dịch).

Thứ tự: danh sách mã (mỗi tuần) → tải giá → đặc trưng → dữ liệu nghiên cứu (yếu tố) → tiền ảo → báo cáo.
Không có phiên mới (cuối tuần, nghỉ lễ, đã chạy rồi) thì ghi runs = skipped. Lỗi thì ghi runs = failed và
gửi thông báo qua các kênh đã điền trong .env (src/notify). Tuần vừa khép lại thì gửi thêm báo cáo tuần.

Chạy: python daily_run.py
"""
from __future__ import annotations

import time
import traceback

import pandas as pd

from src import notify
from src.config import get_path, get_settings
from src.data import universe
from src.data.fetch import update_many
from src.features import build
from src.paper import live, weekly
from src.research.run import build_dataset, load_inputs
from src.storage import backup
from src.storage.db import connect, init_db
from src.utils.logging import get_logger

log = get_logger("daily_run")
MAX_FAILED_SHARE = 0.1     # quá 10% số mã tải lỗi thì dừng, không giao dịch ảo trên dữ liệu thiếu
STALE_HOURS = 3            # lần chạy "running" cũ hơn thế coi là đã chết (máy tắt giữa chừng)


def _now() -> str:
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds")


def another_running(conn, now: str | None = None) -> bool:
    """Có lần chạy khác đang chạy (Task Scheduler và chạy tay trùng nhau) thì không chạy song song."""
    since = (pd.Timestamp(now or _now()) - pd.Timedelta(hours=STALE_HOURS)).isoformat(timespec="seconds")
    return conn.execute("SELECT COUNT(*) FROM runs WHERE status = 'running' AND started_at > ?",
                        (since,)).fetchone()[0] > 0


def health_warnings(conn, today: pd.Timestamp | None = None) -> list[str]:
    """Cảnh báo sức khoẻ: lỗi liên tiếp, lâu không có lần chạy thành công."""
    out = []
    statuses = [r[0] for r in conn.execute(
        "SELECT status FROM runs WHERE status IN ('success', 'failed', 'skipped') ORDER BY id DESC LIMIT 10")]
    streak = next((i for i, st in enumerate(statuses) if st != "failed"), len(statuses))
    if streak >= 2:
        out.append(f"{streak} lần chạy gần nhất đều lỗi")
    last = conn.execute("SELECT MAX(started_at) FROM runs WHERE status = 'success'").fetchone()[0]
    if last:
        today = today if today is not None else pd.Timestamp.now(tz="Asia/Ho_Chi_Minh")
        today = (today.tz_localize(None) if today.tzinfo else today).normalize()
        last_day = pd.Timestamp(last).tz_localize(None).normalize()
        gap = len(pd.bdate_range(last_day, today)) - 1
        if gap > 2:
            out.append(f"đã {gap} ngày làm việc chưa có lần chạy thành công (lần cuối {last_day:%d/%m})")
    return out


def main() -> None:
    init_db()
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        started_at = _now()
        if another_running(conn, started_at):
            log.warning("Đang có một lần chạy khác, bỏ qua")
            return
        warnings = health_warnings(conn)
        run_id = conn.execute("INSERT INTO runs (started_at, status) VALUES (?, 'running')", (started_at,)).lastrowid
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
            if warnings:
                text += "\n\n⚠ Sức khoẻ hệ thống: " + "; ".join(warnings)
            print(text)
            notify.send(text)
        if failed:
            message += f" | mã lỗi: {', '.join(failed)}"
    except BaseException as exc:  # noqa: BLE001 - ghi lại mọi lỗi kể cả SystemExit
        message = f"{type(exc).__name__}: {exc}"
        log.error("Pipeline lỗi: %s\n%s", message, traceback.format_exc())
        notify.send(f"StockAssistant: pipeline lỗi – {message}")
    finally:
        message += f" ({time.monotonic() - started:.0f} giây)"
        with connect() as conn:
            conn.execute("UPDATE runs SET finished_at = ?, status = ?, message = ? WHERE id = ?",
                         (_now(), status, message[:2000], run_id))
        log.info("Kết thúc: %s – %s", status, message)
        if status == "success":
            try:
                backup.backup()
            except Exception as exc:  # noqa: BLE001 - sao lưu lỗi không làm hỏng lần chạy
                log.error("Sao lưu lỗi: %s", exc)
                notify.send(f"StockAssistant: sao lưu cơ sở dữ liệu lỗi – {exc}")
            try:
                report = weekly.maybe_report()
                if report:
                    print("\n" + report)
                    notify.send(report)
            except Exception as exc:  # noqa: BLE001 - báo cáo tuần lỗi không làm hỏng lần chạy
                log.error("Báo cáo tuần lỗi: %s", exc)
    if status == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
