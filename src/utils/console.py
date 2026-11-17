"""Console tiếng Việt: Windows mặc định cp1252 nên in tiếng Việt dễ lỗi UnicodeEncodeError."""
from __future__ import annotations

import sys


def utf8_stdout() -> None:
    """Đặt stdout (và stderr) sang UTF-8; bỏ qua nếu luồng không hỗ trợ (ví dụ khi pytest bắt đầu ra)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")
