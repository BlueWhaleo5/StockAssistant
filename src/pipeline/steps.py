"""Các bước của pipeline hằng ngày, chạy độc lập từng bước (cho Airflow điều phối).

Cùng làm việc như daily_run.py nhưng tách thành bước riêng để bộ điều phối có thể thử lại từng bước, hiện từng bước
lỗi/thành công và bỏ qua phần sau khi không có phiên mới. daily_run.py vẫn là bản chạy chính cho đến khi bản này
được kiểm chứng; cả hai dùng chung các hàm gốc và chung bảng `runs` (khoá chặn chạy song song).

    python -m src.pipeline.steps <bước> --run-key <khoá>

Các bước theo thứ tự: start, refresh_universe, fetch_prices, build_features, build_research, paper_trade, notify,
backup, weekly_report, finish. Trạng thái chuyển giữa các bước nằm ở data/processed/pipeline/<khoá>.json.

Mã thoát: 0 thành công; SKIP_EXIT (99) = không cần làm tiếp (Airflow đánh dấu "skipped" và bỏ qua các bước sau);
khác: lỗi (Airflow thử lại hoặc đánh dấu thất bại).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from src.config import get_path
from src.storage.db import connect, init_db
from src.utils.console import utf8_stdout
from src.utils.logging import get_logger

log = get_logger("pipeline")
SKIP_EXIT = 99
MAX_FAILED_SHARE = 0.1       # như daily_run: quá 10% số mã tải lỗi thì dừng, không giao dịch ảo trên dữ liệu thiếu
STALE_HOURS = 3              # như daily_run: lần chạy "running" cũ hơn thế coi là đã chết
KEY_RE = re.compile(r"^[A-Za-z0-9_.:+-]{1,100}$")


class Skip(Exception):  # noqa: N818 - không phải lỗi: báo hiệu bỏ qua phần còn lại
    """Không cần làm tiếp (ví dụ không có phiên mới)."""


def _now() -> str:
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds")


# ------------------------------------------------------------------ trạng thái giữa các bước

def state_file(run_key: str) -> Path:
    if not KEY_RE.fullmatch(run_key):
        raise ValueError(f"Khoá lần chạy không hợp lệ: {run_key!r}")
    path = get_path("processed") / "pipeline"
    path.mkdir(parents=True, exist_ok=True)
    return path / (re.sub(r"[^A-Za-z0-9_.-]", "_", run_key) + ".json")


def load_state(run_key: str) -> dict:
    path = state_file(run_key)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save_state(run_key: str, state: dict) -> None:
    path = state_file(run_key)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


# ------------------------------------------------------------------ các bước

def start(key: str, state: dict) -> None:
    from daily_run import another_running, health_warnings

    init_db()
    with connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        started_at = _now()
        if another_running(conn, started_at):
            raise Skip("Đang có một lần chạy khác")
        state["warnings"] = health_warnings(conn)
        state["run_id"] = conn.execute("INSERT INTO runs (started_at, status) VALUES (?, 'running')",
                                       (started_at,)).lastrowid
    state["started_epoch"] = time.time()


def refresh_universe(key: str, state: dict) -> None:
    from src.data import universe

    universe.refresh()


def fetch_prices(key: str, state: dict) -> None:
    from src.data import universe
    from src.data.fetch import update_many

    symbols = universe.tracked_symbols()
    failed = update_many(symbols)
    state["failed_symbols"] = failed
    if len(failed) > MAX_FAILED_SHARE * len(symbols):
        raise RuntimeError(f"{len(failed)}/{len(symbols)} mã tải lỗi: {', '.join(failed[:20])}")


def build_features(key: str, state: dict) -> None:
    from src.features import build

    build.main()


def build_research(key: str, state: dict) -> None:
    from src.config import get_settings
    from src.research.run import build_dataset, load_inputs

    s = get_settings()
    data = build_dataset(load_inputs(s), s)
    data.to_parquet(get_path("processed") / "research.parquet", index=False)


def paper_trade(key: str, state: dict) -> None:
    from src.paper import live

    text = live.daily()
    if text is None:
        state["status"], state["message"] = "skipped", "không có phiên mới"
        raise Skip("Không có phiên mới")
    state["status"], state["message"] = "success", text.splitlines()[0]
    state["report"] = text


def notify_report(key: str, state: dict) -> None:
    from src import notify

    text = state["report"]
    if state.get("warnings"):
        text += "\n\n⚠ Sức khoẻ hệ thống: " + "; ".join(state["warnings"])
    print(text)
    notify.send(text)


def backup_db(key: str, state: dict) -> None:
    from src.storage import backup

    backup.backup()


def weekly_report(key: str, state: dict) -> None:
    from src import notify
    from src.paper import weekly

    report = weekly.maybe_report()
    if report:
        print("\n" + report)
        notify.send(report)


def finish(key: str, state: dict) -> None:
    """Ghi kết quả cuối vào bảng runs (cho dashboard và cảnh báo sức khoẻ); lỗi thì gửi thông báo."""
    from src import notify

    if "run_id" not in state:                      # start bị bỏ qua (đang có lần chạy khác) hoặc chưa kịp chạy
        log.info("Không có lần chạy nào để kết thúc (khoá %s)", key)
        return
    status = state.get("status") if not state.get("error") else "failed"
    status = status or "failed"                    # một bước giữa chừng chết mà không kịp ghi lỗi
    message = state.get("error") or state.get("message") or "bước giữa chừng không hoàn tất"
    if state.get("failed_symbols"):
        message += f" | mã lỗi: {', '.join(state['failed_symbols'])}"
    message += f" ({time.time() - state.get('started_epoch', time.time()):.0f} giây)"
    with connect() as conn:
        conn.execute("UPDATE runs SET finished_at = ?, status = ?, message = ? WHERE id = ?",
                     (_now(), status, message[:2000], state["run_id"]))
    log.info("Kết thúc: %s – %s", status, message)
    if status == "failed":
        notify.send(f"StockAssistant: pipeline lỗi – {message}")
        raise SystemExit(1)


STEPS: dict[str, Callable[[str, dict], None]] = {
    "start": start, "refresh_universe": refresh_universe, "fetch_prices": fetch_prices,
    "build_features": build_features, "build_research": build_research, "paper_trade": paper_trade,
    "notify": notify_report, "backup": backup_db, "weekly_report": weekly_report, "finish": finish,
}
# Bước phụ: lỗi không làm hỏng lần chạy (giống daily_run). Chúng báo lỗi cho Airflow nhưng không đổi kết quả chạy.
OPTIONAL = {"backup", "weekly_report", "notify"}


def run_step(name: str, run_key: str) -> int:
    """Chạy một bước. Trả về mã thoát (xem đầu file)."""
    if name not in STEPS:
        raise ValueError(f"Không có bước {name!r}. Có: {', '.join(STEPS)}")
    state = load_state(run_key)
    try:
        STEPS[name](run_key, state)
        code = 0
    except Skip as why:
        log.info("Bước %s: bỏ qua (%s)", name, why)
        code = SKIP_EXIT
    except SystemExit as exc:
        code = int(exc.code) if isinstance(exc.code, int) else 1
        if name != "finish":
            state["error"] = f"SystemExit: {exc.code}"
    except Exception as exc:  # noqa: BLE001 - ghi lại mọi lỗi để bước finish báo cáo
        log.error("Bước %s lỗi: %s\n%s", name, exc, traceback.format_exc())
        if name not in OPTIONAL:
            state["error"] = f"{type(exc).__name__}: {exc}"
        code = 1
    if name != "finish" or "run_id" in state:
        save_state(run_key, state)
    return code


def main() -> None:
    utf8_stdout()
    parser = argparse.ArgumentParser(description="Chạy một bước của pipeline hằng ngày")
    parser.add_argument("step", choices=list(STEPS))
    parser.add_argument("--run-key", required=True, help="khoá của lần chạy (Airflow: run_id)")
    args = parser.parse_args()
    sys.exit(run_step(args.step, args.run_key))


if __name__ == "__main__":
    main()
