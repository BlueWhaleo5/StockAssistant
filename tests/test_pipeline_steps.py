"""Các bước pipeline: trạng thái giữa các bước, bỏ qua khi không có phiên mới, ghi kết quả vào bảng runs."""
import sqlite3

import pytest

from src.pipeline import steps
from src.storage import db


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Database và thư mục trạng thái tạm; chặn gửi thông báo thật."""
    database = tmp_path / "t.db"
    monkeypatch.setattr(db, "get_path", lambda key: database)
    monkeypatch.setattr(steps, "get_path", lambda key: tmp_path)
    sent = []
    monkeypatch.setattr("src.notify.send", lambda text, title=None: sent.append(text) or True)
    monkeypatch.setattr(steps, "_now", lambda: "2026-11-17T15:30:00+07:00")
    db.init_db()
    return {"db": database, "sent": sent, "tmp": tmp_path}


def _runs(env):
    return sqlite3.connect(env["db"]).execute("SELECT status, message FROM runs ORDER BY id").fetchall()


def test_state_roundtrip_and_key_validation(env):
    steps.save_state("scheduled__2026-11-17T08:30:00+00:00", {"a": [1, "é"]})
    assert steps.load_state("scheduled__2026-11-17T08:30:00+00:00") == {"a": [1, "é"]}
    assert steps.load_state("khong-co") == {}
    for bad in ["../x", "a/b", "", "a b", "x" * 101]:
        with pytest.raises(ValueError):
            steps.state_file(bad)


def test_unknown_step(env):
    with pytest.raises(ValueError):
        steps.run_step("khong-co", "k")


def test_start_creates_running_row_and_blocks_second_run(env):
    assert steps.run_step("start", "k1") == 0
    assert _runs(env) == [("running", None)] and "run_id" in steps.load_state("k1")
    assert steps.run_step("start", "k2") == steps.SKIP_EXIT          # lần chạy thứ hai bị chặn
    assert len(_runs(env)) == 1 and "run_id" not in steps.load_state("k2")


def test_happy_path_ends_success(env, monkeypatch):
    monkeypatch.setitem(steps.STEPS, "paper_trade",
                        lambda k, s: s.update(status="success", message="Tiền ảo, phiên X", report="Tiền ảo, phiên X\nchi tiết"))
    monkeypatch.setitem(steps.STEPS, "fetch_prices", lambda k, s: s.update(failed_symbols=["AAA"]))
    for name in ["start", "fetch_prices", "paper_trade", "notify"]:
        assert steps.run_step(name, "k") == 0
    assert steps.run_step("finish", "k") == 0
    (status, message), = _runs(env)
    assert status == "success" and message.startswith("Tiền ảo, phiên X | mã lỗi: AAA (")
    assert env["sent"] == ["Tiền ảo, phiên X\nchi tiết"]


def test_notify_appends_health_warnings(env, monkeypatch):
    steps.save_state("k", {"report": "Báo cáo", "warnings": ["2 lần chạy gần nhất đều lỗi"]})
    assert steps.run_step("notify", "k") == 0
    assert env["sent"] == ["Báo cáo\n\n⚠ Sức khoẻ hệ thống: 2 lần chạy gần nhất đều lỗi"]


def test_no_new_session_is_skipped_not_failed(env, monkeypatch):
    monkeypatch.setattr("src.paper.live.daily", lambda: None)
    assert steps.run_step("start", "k") == 0
    assert steps.run_step("paper_trade", "k") == steps.SKIP_EXIT        # Airflow bỏ qua các bước sau
    assert steps.run_step("finish", "k") == 0                           # nhưng finish vẫn chạy và ghi "skipped"
    assert _runs(env)[0][0] == "skipped" and env["sent"] == []


def test_failed_step_marks_run_failed_and_notifies(env, monkeypatch):
    def boom(k, s):
        raise RuntimeError("40/400 mã tải lỗi")
    monkeypatch.setitem(steps.STEPS, "fetch_prices", boom)
    assert steps.run_step("start", "k") == 0
    assert steps.run_step("fetch_prices", "k") == 1
    assert steps.run_step("finish", "k") == 1                           # finish báo lỗi để cả lần chạy đỏ
    (status, message), = _runs(env)
    assert status == "failed" and "RuntimeError: 40/400 mã tải lỗi" in message
    assert env["sent"] == [f"StockAssistant: pipeline lỗi – {message}"]


def test_optional_step_failure_does_not_fail_run(env, monkeypatch):
    def boom(k, s):
        raise OSError("đĩa đầy")
    monkeypatch.setitem(steps.STEPS, "backup", boom)
    steps.run_step("start", "k")
    steps.save_state("k", {**steps.load_state("k"), "status": "success", "message": "ok"})
    assert steps.run_step("backup", "k") == 1                           # task Airflow đỏ để bạn thấy...
    assert steps.run_step("finish", "k") == 0                           # ...nhưng kết quả chạy vẫn thành công
    assert _runs(env)[0][0] == "success"


def test_crash_between_steps_is_failed(env):
    steps.run_step("start", "k")                                        # các bước sau chết hẳn, không ghi gì
    assert steps.run_step("finish", "k") == 1
    assert _runs(env)[0][0] == "failed"


def test_finish_without_start_is_noop(env):
    assert steps.run_step("finish", "ghost") == 0
    assert _runs(env) == [] and not (env["tmp"] / "pipeline" / "ghost.json").exists()
