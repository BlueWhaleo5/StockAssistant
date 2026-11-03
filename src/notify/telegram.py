"""Gửi tin nhắn Telegram qua HTTP API (không cần thư viện bot).

Chưa điền TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID trong .env thì bỏ qua. Lỗi mạng không làm dừng pipeline.
"""
from __future__ import annotations

import requests

from src.config import get_env
from src.utils.logging import get_logger

log = get_logger(__name__)
API = "https://api.telegram.org/bot{token}/sendMessage"
MAX_LEN = 4000   # Telegram giới hạn 4096 ký tự mỗi tin


def send(text: str) -> bool:
    token, chat_id = get_env("TELEGRAM_BOT_TOKEN"), get_env("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    if len(text) > MAX_LEN:
        text = text[:MAX_LEN] + "\n…(rút gọn)"
    try:
        r = requests.post(API.format(token=token), json={"chat_id": chat_id, "text": text}, timeout=15)
        if not r.ok:
            log.warning("Telegram trả lỗi %s: %s", r.status_code, r.text[:200])
        return r.ok
    except requests.RequestException as exc:
        log.warning("Không gửi được Telegram: %s", exc)
        return False
