"""Theo dõi thí nghiệm nghiên cứu bằng MLflow (tuỳ chọn, không bao giờ nằm trên đường chạy thật).

Quy tắc an toàn:
- CHỈ module nghiên cứu (distribution, p2b, flow_factors, ...) được gọi module này. Pipeline hằng ngày, sổ lệnh ảo
  (src/paper), daily_run.py và mô hình đang chạy tiền ảo KHÔNG import nó và không bao giờ bị ảnh hưởng.
- MLflow không có trong .venv chạy thật; nó chỉ được cài trong .venv-mlflow. Không cài được MLflow thì mọi hàm ở đây là no-op.
- Kho theo dõi nằm ở mlflow-data/ (database SQLite và thư mục artifacts), tách hẳn data/, models/, reports/.
- Đặt MLFLOW_DISABLE=1 để tắt ngay cả khi MLflow đã cài.

Dùng:
    from src.research import tracking
    with tracking.run("p1_flows", "full-10-nhom", params={"groups": 10}) as t:
        t.log_metrics({"ic_diff": 0.0076})
        t.log_dict(report, "report.json")
    tracking.log_report("p1_flows", report, params={...})     # ghi cả báo cáo JSON: metric phẳng + file đính kèm

Xem kết quả: scripts\\mlflow_ui.ps1   (giao diện tại http://127.0.0.1:5000, chỉ máy này).
"""
from __future__ import annotations

import json
import math
import os
import re
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from src.config import ROOT
from src.utils.logging import get_logger

log = get_logger(__name__)
# Tên có dấu gạch ngang để KHÔNG thể import được: thư mục tên "mlflow" sẽ che thư viện mlflow (xem enabled()).
STORE = ROOT / "mlflow-data"
MAX_METRICS = 400            # chặn báo cáo lồng sâu làm tràn số metric
MAX_DEPTH = 5
_BAD = re.compile(r"[^A-Za-z0-9_\-. /]")


def tracking_uri() -> str:
    return os.environ.get("MLFLOW_TRACKING_URI") or f"sqlite:///{(STORE / 'mlflow.db').as_posix()}"


def enabled() -> bool:
    if os.environ.get("MLFLOW_DISABLE") == "1":
        return False
    try:
        import mlflow
    except ImportError:
        return False
    return hasattr(mlflow, "start_run")      # thư mục/gói trùng tên "mlflow" không có hàm này


def flatten(obj: Any, prefix: str = "", depth: int = 0) -> dict[str, float]:
    """Các giá trị số/bool trong dict lồng nhau thành metric phẳng 'a.b.c'. Bỏ list, chuỗi, NaN/inf."""
    out: dict[str, float] = {}
    if depth > MAX_DEPTH:
        return out
    if isinstance(obj, Mapping):
        for k, v in obj.items():
            key = _BAD.sub("_", str(k))
            out.update(flatten(v, f"{prefix}.{key}" if prefix else key, depth + 1))
    elif isinstance(obj, bool):
        out[prefix] = float(obj)
    elif isinstance(obj, int | float) and math.isfinite(obj):
        out[prefix] = float(obj)
    return dict(list(out.items())[:MAX_METRICS])


def _git_tags() -> dict[str, str]:
    """Phiên bản mã nguồn dùng cho lần chạy: commit và có sửa chưa commit hay không."""
    try:
        def git(*args: str) -> str:
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=10,
                                  check=True).stdout.strip()
        return {"git.commit": git("rev-parse", "--short", "HEAD"),
                "git.dirty": str(bool(git("status", "--porcelain")))}
    except (OSError, subprocess.SubprocessError):
        return {}


class Tracker:
    """Gắn với một run MLflow; bản no-op khi MLflow tắt."""

    def __init__(self, mlflow_module: Any | None):
        self._m = mlflow_module

    @property
    def active(self) -> bool:
        return self._m is not None

    def log_params(self, params: Mapping[str, Any]) -> None:
        if self._m:
            self._m.log_params({_BAD.sub("_", str(k)): str(v)[:500] for k, v in params.items()})

    def log_metrics(self, metrics: Mapping[str, float], step: int | None = None) -> None:
        if self._m:
            clean = {_BAD.sub("_", k): float(v) for k, v in metrics.items() if math.isfinite(float(v))}
            self._m.log_metrics(clean, step=step)

    def log_dict(self, obj: Any, filename: str) -> None:
        """Đính kèm một đối tượng JSON làm file artifact."""
        if self._m:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / filename
                path.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
                self._m.log_artifact(str(path))

    def set_tags(self, tags: Mapping[str, str]) -> None:
        if self._m:
            self._m.set_tags({k: str(v) for k, v in tags.items()})


@contextmanager
def run(experiment: str, name: str, params: Mapping[str, Any] | None = None,
        tags: Mapping[str, str] | None = None) -> Iterator[Tracker]:
    """Một lần chạy được theo dõi. Lỗi của MLflow chỉ ghi cảnh báo, không bao giờ làm hỏng nghiên cứu đang chạy."""
    if not enabled():
        yield Tracker(None)
        return
    import mlflow

    try:
        STORE.mkdir(parents=True, exist_ok=True)
        mlflow.set_tracking_uri(tracking_uri())
        if not mlflow.get_experiment_by_name(experiment):
            mlflow.create_experiment(experiment, artifact_location=(STORE / "artifacts" / experiment).as_uri())
        mlflow.set_experiment(experiment)
        active = mlflow.start_run(run_name=name)
    except Exception as exc:  # noqa: BLE001 - theo dõi hỏng không được chặn nghiên cứu
        log.warning("MLflow không khởi động được, bỏ qua theo dõi: %s", exc)
        yield Tracker(None)
        return
    try:
        tracker = Tracker(mlflow)
        try:
            tracker.set_tags({**_git_tags(), **(tags or {})})
            if params:
                tracker.log_params(params)
        except Exception as exc:  # noqa: BLE001
            log.warning("MLflow: không ghi được tham số: %s", exc)
        yield tracker
        mlflow.end_run("FINISHED")
    except BaseException:
        mlflow.end_run("FAILED")
        raise
    finally:
        if mlflow.active_run() is active:
            mlflow.end_run()


def log_report(experiment: str, report: Mapping[str, Any], name: str | None = None,
               params: Mapping[str, Any] | None = None, tags: Mapping[str, str] | None = None) -> None:
    """Ghi cả báo cáo (dict) của một thí nghiệm: metric phẳng + toàn bộ JSON làm file đính kèm. Không bao giờ ném lỗi."""
    if not enabled():
        return
    label = name or "run"
    try:
        with run(experiment, label, params, tags) as t:
            if t.active:
                t.log_metrics(flatten(report))
                t.log_dict(report, "report.json")
    except Exception as exc:  # noqa: BLE001
        log.warning("MLflow: không ghi được báo cáo %s: %s", experiment, exc)
