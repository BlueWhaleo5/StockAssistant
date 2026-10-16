"""HTTP dùng chung cho các nguồn dữ liệu: header trình duyệt, timeout, retry có backoff."""
from __future__ import annotations

import random
import time

import requests

TIMEOUT = 30
BASE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Content-Type": "application/json",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}


class SourceError(RuntimeError):
    """Nguồn không trả được dữ liệu (lỗi mạng, HTTP hoặc định dạng)."""


def request_json(method: str, url: str, extra_headers: dict | None = None,
                 retries: int = 3, **kwargs):
    headers = {**BASE_HEADERS, **(extra_headers or {})}
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            r = requests.request(method, url, headers=headers, timeout=TIMEOUT, **kwargs)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2 * attempt + random.random())
    raise SourceError(f"{method} {url} thất bại sau {retries} lần: {last_exc}") from last_exc
