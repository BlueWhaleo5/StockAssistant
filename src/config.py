"""Nạp cấu hình từ config/settings.yaml và biến môi trường từ .env."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import overload

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


@lru_cache(maxsize=1)
def get_settings(path: str | Path | None = None) -> dict:
    """Đọc settings.yaml một lần và cache lại."""
    cfg_path = Path(path) if path else ROOT / "config" / "settings.yaml"
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_path(key: str) -> Path:
    """Trả về đường dẫn tuyệt đối cho một mục trong settings['paths'], tạo thư mục nếu cần."""
    p = ROOT / get_settings()["paths"][key]
    (p.parent if p.suffix else p).mkdir(parents=True, exist_ok=True)
    return p


@overload
def get_env(name: str) -> str | None: ...
@overload
def get_env(name: str, default: str) -> str: ...
def get_env(name: str, default: str | None = None) -> str | None:
    return os.getenv(name, default)
