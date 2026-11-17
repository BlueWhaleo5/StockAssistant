"""Theo dõi thí nghiệm: phần thuần túy chạy ở mọi nơi; phần dùng MLflow thật chỉ chạy khi MLflow được cài."""
import sys

import pytest

from src.research import tracking


def test_flatten_numeric_leaves_only():
    report = {"a": {"b": 1.5, "c": True, "d": "chữ", "e": [1, 2], "f": float("nan")}, "n": 3, "x y/z": {"k": float("inf")}}
    assert tracking.flatten(report) == {"a.b": 1.5, "a.c": 1.0, "n": 3.0}


def test_flatten_cleans_keys_and_caps_depth_and_size():
    assert tracking.flatten({"k5 R10 (VN30)": {"tổng lợi nhuận": 2}}) == {"k5 R10 _VN30_.t_ng l_i nhu_n": 2.0}
    deep = {"a": {"b": {"c": {"d": {"e": {"f": {"g": 1}}}}}}}
    assert tracking.flatten(deep) == {}                                     # sâu quá MAX_DEPTH: bỏ
    assert len(tracking.flatten({f"m{i}": i for i in range(1000)})) == tracking.MAX_METRICS


def test_disabled_by_env(monkeypatch):
    monkeypatch.setenv("MLFLOW_DISABLE", "1")
    assert not tracking.enabled()
    with tracking.run("x", "y", params={"a": 1}) as t:
        assert not t.active
        t.log_metrics({"m": 1.0})                                           # no-op, không lỗi
        t.log_dict({"a": 1}, "r.json")
    tracking.log_report("x", {"a": 1})                                      # no-op, không lỗi


def test_noop_when_mlflow_missing(monkeypatch):
    monkeypatch.delenv("MLFLOW_DISABLE", raising=False)
    monkeypatch.setitem(sys.modules, "mlflow", None)                        # import mlflow → ImportError
    assert not tracking.enabled()
    tracking.log_report("x", {"a": 1})


def test_real_mlflow_roundtrip(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    monkeypatch.delenv("MLFLOW_DISABLE", raising=False)
    monkeypatch.setattr(tracking, "STORE", tmp_path / "store")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(tmp_path / 'm.db').as_posix()}")
    tracking.log_report("thu_nghiem", {"ic": {"median": 0.052}, "passed": False, "ds": [1, 2]}, name="lan-1",
                        params={"groups": 10})
    mlflow.set_tracking_uri(tracking.tracking_uri())
    exp = mlflow.get_experiment_by_name("thu_nghiem")
    runs = mlflow.search_runs([exp.experiment_id])
    assert len(runs) == 1
    r = runs.iloc[0]
    assert r["metrics.ic.median"] == pytest.approx(0.052) and r["metrics.passed"] == 0.0
    assert r["params.groups"] == "10" and r["status"] == "FINISHED"
    assert (tmp_path / "store" / "artifacts" / "thu_nghiem").exists()


def test_failure_inside_run_marks_failed(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")
    monkeypatch.delenv("MLFLOW_DISABLE", raising=False)
    monkeypatch.setattr(tracking, "STORE", tmp_path / "store")
    monkeypatch.setenv("MLFLOW_TRACKING_URI", f"sqlite:///{(tmp_path / 'm.db').as_posix()}")
    with pytest.raises(RuntimeError), tracking.run("thu_nghiem", "hong"):
        raise RuntimeError("lỗi nghiên cứu")                                 # lỗi gốc phải đi tiếp, không bị nuốt
    mlflow.set_tracking_uri(tracking.tracking_uri())
    runs = mlflow.search_runs([mlflow.get_experiment_by_name("thu_nghiem").experiment_id])
    assert runs.iloc[0]["status"] == "FAILED"
