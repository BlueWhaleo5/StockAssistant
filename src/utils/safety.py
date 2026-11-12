"""Các lớp bảo vệ khi nhận dữ liệu từ bên ngoài và khi nạp file từ đĩa.

- check_symbol: mã chứng khoán dùng làm tên file, chặn ký tự lạ (../, \\, :) từ dữ liệu nguồn.
- redact: che token trong chuỗi trước khi ghi log.
- save_pickle / load_pickle: pickle có thể chạy mã tùy ý khi nạp, nên chỉ nạp file có mã băm
  khớp với file .sha256 do chính chương trình ghi ra cùng lúc.
"""
from __future__ import annotations

import hashlib
import pickle
import re
from pathlib import Path

SYMBOL_RE = re.compile(r"^[A-Z0-9]{2,12}$")


class UnsafeError(ValueError):
    """Dữ liệu hoặc file không qua được kiểm tra an toàn."""


def check_symbol(symbol: str) -> str:
    s = str(symbol).strip().upper()
    if not SYMBOL_RE.fullmatch(s):
        raise UnsafeError(f"Mã không hợp lệ: {symbol!r}")
    return s


def is_valid_symbol(symbol) -> bool:
    return isinstance(symbol, str) and bool(SYMBOL_RE.fullmatch(symbol.strip().upper()))


def redact(text: str, *secrets: str | None) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "***")
    return re.sub(r"bot\d+:[A-Za-z0-9_-]{20,}", "bot***", text)


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_pickle(path: Path, obj) -> None:
    data = pickle.dumps(obj)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    path.with_suffix(path.suffix + ".sha256").write_text(_digest(data), encoding="ascii")


def load_pickle(path: Path):
    """Nạp pickle nếu mã băm khớp; không khớp hoặc thiếu file băm thì ném UnsafeError (không nạp)."""
    data = path.read_bytes()
    sig = path.with_suffix(path.suffix + ".sha256")
    if not sig.exists() or sig.read_text(encoding="ascii").strip() != _digest(data):
        raise UnsafeError(f"{path.name}: mã băm không khớp, không nạp")
    return pickle.loads(data)  # noqa: S301 - đã kiểm tra mã băm
