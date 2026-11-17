"""Tạo airflow/.env với bí mật ngẫu nhiên (chỉ khi chưa có; không ghi đè).

    python scripts/airflow_env.py

File .env chứa mật khẩu đăng nhập Airflow, khoá mã hoá (Fernet), khoá JWT và mật khẩu database của Airflow.
File đã nằm trong .gitignore. Mở file này để xem mật khẩu đăng nhập; script không in bí mật ra màn hình.
"""
from __future__ import annotations

import base64
import os
import secrets
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / "airflow" / ".env"


def render() -> str:
    fernet = base64.urlsafe_b64encode(os.urandom(32)).decode()      # đúng định dạng khoá Fernet: 32 byte base64
    return "\n".join([
        "# Bí mật của Airflow, sinh bởi scripts/airflow_env.py. Không commit, không chia sẻ.",
        "AIRFLOW_UID=50000",
        "AIRFLOW_ADMIN_USER=admin",
        f"AIRFLOW_ADMIN_PASSWORD={secrets.token_urlsafe(18)}",
        f"POSTGRES_PASSWORD={secrets.token_urlsafe(24)}",
        f"FERNET_KEY={fernet}",
        f"JWT_SECRET={secrets.token_urlsafe(48)}",
        "",
    ])


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")      # console Windows mặc định cp1252
    if TARGET.exists():
        print(f"{TARGET} đã có, giữ nguyên (xoá file nếu muốn tạo lại; tạo lại sẽ làm mất đăng nhập và dữ liệu Airflow cũ).")
        return 0
    TARGET.write_text(render(), encoding="utf-8")
    try:
        TARGET.chmod(0o600)
    except OSError:
        pass
    print(f"Đã tạo {TARGET}. Mở file này để xem tài khoản và mật khẩu đăng nhập.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
