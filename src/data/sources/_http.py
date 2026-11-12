"""HTTP dùng chung cho các nguồn dữ liệu: header trình duyệt, timeout, retry có backoff.

An toàn: chỉ gọi HTTPS tới các máy chủ trong ALLOWED_HOSTS, kiểm chứng chỉ TLS (mặc định của requests),
không đi theo chuyển hướng, giới hạn kích thước phản hồi và chỉ nhận JSON.
"""
from __future__ import annotations

import json
import random
import time
from urllib.parse import urlsplit

import requests

TIMEOUT = 30
MAX_BYTES = 50 * 1024 * 1024        # phản hồi lớn hơn 50 MB coi là bất thường
ALLOWED_HOSTS = frozenset({"kbbuddywts.kbsec.com.vn", "trading.vietcap.com.vn", "iq.vietcap.com.vn"})
BASE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


class SourceError(RuntimeError):
    """Nguồn không trả được dữ liệu (lỗi mạng, HTTP hoặc định dạng)."""


def check_url(url: str) -> None:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise SourceError(f"Chặn yêu cầu tới địa chỉ ngoài danh sách cho phép: {parts.scheme}://{parts.hostname}")


def _read_json(r: requests.Response):
    if r.is_redirect:
        raise SourceError(f"Nguồn chuyển hướng tới {r.headers.get('Location')!r}, không đi theo")
    r.raise_for_status()
    ctype = r.headers.get("Content-Type", "")
    if "json" not in ctype and "text/plain" not in ctype:
        raise SourceError(f"Nguồn trả về kiểu {ctype!r}, không phải JSON")
    size = int(r.headers.get("Content-Length") or 0)
    if size > MAX_BYTES:
        raise SourceError(f"Phản hồi quá lớn ({size} byte)")
    body = bytearray()
    for chunk in r.iter_content(64 * 1024):
        body += chunk
        if len(body) > MAX_BYTES:
            raise SourceError("Phản hồi quá lớn, dừng đọc")
    return json.loads(body)


def request_json(method: str, url: str, extra_headers: dict | None = None,
                 retries: int = 3, **kwargs):
    check_url(url)
    headers = {**BASE_HEADERS, **(extra_headers or {})}
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with requests.request(method, url, headers=headers, timeout=TIMEOUT, stream=True,
                                  allow_redirects=False, verify=True, **kwargs) as r:
                return _read_json(r)
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2 * attempt + random.random())
    raise SourceError(f"{method} {url} thất bại sau {retries} lần: {last_exc}") from last_exc
