from src.config import get_settings, get_path


def test_settings_load():
    s = get_settings()
    assert s["market"]["symbols"], "cần ít nhất một mã"
    assert 0 < s["target"]["threshold"] < 1
    assert s["costs"]["min_hold_days"] >= 2  # T+2


def test_paths_resolve():
    for key in ["raw", "processed", "models", "logs"]:
        assert get_path(key).exists()
