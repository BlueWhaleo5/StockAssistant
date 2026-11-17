"""Nạp các báo cáo nghiên cứu đã có (reports/research/*.json) vào MLflow để xem lịch sử thí nghiệm.

    .venv-mlflow/Scripts/python.exe scripts/mlflow_backfill.py

CHỈ ĐỌC reports/research/*.json; chỉ ghi vào mlflow-data/. Chạy lại nhiều lần an toàn: báo cáo nào đã nạp (cùng tên file và
cùng thời điểm sửa file) thì bỏ qua. Không đụng data/, models/, danh mục tiền ảo hay database.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ROOT  # noqa: E402
from src.research import tracking  # noqa: E402

EXPERIMENTS = {            # tên file → (experiment, mô tả)
    "factors.json": "r1_factors",
    "model.json": "r2_model_rank",
    "combos.json": "r3_r4_combos",
    "robustness.json": "robustness_model10",
    "largecap.json": "largecap",
    "capital.json": "capital",
    "survivorship.json": "p3_survivorship",
    "distribution_full.json": "seed_distribution",
    "p1_flows.json": "p1_flows",
    "p2_fundamentals.json": "p2_fundamentals",
    "p2b.json": "p2b_fundamentals_ranked",
    "p7_sectors.json": "p7_sectors",
}
BIG = {"trials", "rows"}   # danh sách dài: nằm trong file đính kèm, không đưa vào metric


def already_loaded(mlflow, experiment: str, source: str, mtime: str) -> bool:
    exp = mlflow.get_experiment_by_name(experiment)
    if exp is None:
        return False
    found = mlflow.search_runs([exp.experiment_id], filter_string=f"tags.source_file = '{source}' and tags.source_mtime = '{mtime}'")
    return len(found) > 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if not tracking.enabled():
        print("MLflow chưa cài hoặc đang tắt. Chạy bằng .venv-mlflow.")
        return 1
    import mlflow

    mlflow.set_tracking_uri(tracking.tracking_uri())
    folder = ROOT / "reports" / "research"
    done = skipped = 0
    for filename, experiment in EXPERIMENTS.items():
        path = folder / filename
        if not path.exists():
            continue
        mtime = f"{path.stat().st_mtime:.0f}"
        if already_loaded(mlflow, experiment, filename, mtime):
            skipped += 1
            continue
        report = json.loads(path.read_text(encoding="utf-8"))
        slim = {k: v for k, v in report.items() if k not in BIG} if isinstance(report, dict) else {}
        tracking.log_report(experiment, slim, name=f"nạp-lại {filename}",
                            tags={"backfilled": "true", "source_file": filename, "source_mtime": mtime})
        print(f"đã nạp {filename} → {experiment}")
        done += 1
    print(f"Xong: nạp {done}, bỏ qua {skipped} (đã có).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
