"""Giai đoạn 4: gửi tin nhắn Telegram qua HTTP API (không cần thư viện bot)."""
from __future__ import annotations

import requests

from src.config import get_env

API = "https://api.telegram.org/bot{token}/sendMessage"


def send(text: str) -> bool:
    token, chat_id = get_env("TELEGRAM_BOT_TOKEN"), get_env("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        return False
    r = requests.post(API.format(token=token),
                      json={"chat_id": chat_id, "text": text}, timeout=15)
    return r.ok
