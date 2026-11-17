from src.config import get_path, get_settings


def test_settings_load():
    s = get_settings()
    assert s["market"]["symbols"], "cần ít nhất một mã"
    assert 0 < s["target"]["threshold"] < 1
    assert s["costs"]["min_hold_days"] >= 2  # T+2


def test_thresholds_are_numbers():
    """PyYAML đọc 1.0e9 thành chuỗi (cần 1.0e+9); mọi ngưỡng phải là số thật."""
    s = get_settings()
    numeric = [s["capital"]["amount"], s["capital"]["lot_size"], s["market"]["request_pause"],
               s["universe"]["min_avg_value_20d"], s["universe"]["min_listed_sessions"],
               s["universe"]["refresh_days"], *s["screener"].values(), *s["costs"].values(),
               s["target"]["horizon_days"], s["target"]["threshold"], s["model"]["prob_threshold"]]
    assert all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in numeric), numeric


def test_paths_resolve():
    for key in ["raw", "processed", "models", "logs"]:
        assert get_path(key).exists()
