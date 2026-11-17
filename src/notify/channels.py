"""Gửi thông báo qua nhiều kênh. Điền kênh nào trong .env thì gửi qua kênh đó; bỏ trống hết thì không gửi.

Kênh (biến .env):
- email:    EMAIL_USER, EMAIL_PASSWORD [, EMAIL_TO, EMAIL_SMTP_HOST, EMAIL_SMTP_PORT]   (Gmail: mật khẩu ứng dụng)
- ntfy:     NTFY_TOPIC [, NTFY_SERVER, NTFY_TOKEN]       (đẩy thông báo lên điện thoại, app ntfy)
- discord:  DISCORD_WEBHOOK_URL
- slack:    SLACK_WEBHOOK_URL
- teams:    TEAMS_WEBHOOK_URL                            (Teams → Workflows → "Post to a channel when a webhook request is received")
- whatsapp: WHATSAPP_PHONE, WHATSAPP_APIKEY             (qua dịch vụ miễn phí CallMeBot)
- telegram: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

An toàn: chỉ HTTPS, mỗi kênh chỉ gửi tới đúng tên miền của dịch vụ đó, không đi theo chuyển hướng, che
URL webhook / token / mật khẩu trong log. Lỗi mạng không làm dừng pipeline.

Thử: python -m src.notify    (gửi tin thử qua mọi kênh đã điền, in kết quả từng kênh)
"""
from __future__ import annotations

import smtplib
import ssl
from collections.abc import Callable
from email.message import EmailMessage
from urllib.parse import urlsplit

import requests

from src.config import get_env
from src.utils.logging import get_logger
from src.utils.safety import UnsafeError, redact

log = get_logger(__name__)
TIMEOUT = 15

# Tên miền hợp lệ của từng dịch vụ webhook (khớp chính xác hoặc là tên miền con).
WEBHOOK_HOSTS = {
    "discord": ("discord.com", "discordapp.com"),
    "slack": ("hooks.slack.com",),
    "teams": ("logic.azure.com", "api.powerplatform.com", "webhook.office.com"),
}


def check_webhook(url: str, service: str) -> str:
    """URL phải là HTTPS và thuộc tên miền của dịch vụ; tránh dán nhầm URL lạ vào .env."""
    parts = urlsplit(url.strip())
    host = (parts.hostname or "").lower()
    allowed = WEBHOOK_HOSTS[service]
    if parts.scheme != "https" or not any(host == h or host.endswith("." + h) for h in allowed):
        raise UnsafeError(f"{service}: URL webhook không hợp lệ (cần https và tên miền {', '.join(allowed)})")
    return url.strip()


def chunks(text: str, limit: int) -> list[str]:
    """Cắt tin dài thành nhiều tin theo ranh giới dòng (dòng quá dài thì cắt cứng)."""
    out, cur = [], ""
    for line in text.splitlines():
        while len(line) > limit:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:limit])
            line = line[limit:]
        if cur and len(cur) + 1 + len(line) > limit:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out or [""]


def _need(name: str) -> str:
    """Giá trị biến môi trường bắt buộc của một kênh (configured() đã bảo đảm có, đây là lớp phòng thủ)."""
    value = get_env(name)
    if not value:
        raise UnsafeError(f"Thiếu biến môi trường {name}")
    return value


def _post(url: str, secrets: tuple, **kwargs) -> None:
    r = requests.post(url, timeout=TIMEOUT, allow_redirects=False, **kwargs)
    if not r.ok:
        raise RuntimeError(f"HTTP {r.status_code}: {redact(r.text[:200], *secrets)}")


# ------------------------------------------------------------------ từng kênh

def _email(text: str, title: str) -> None:
    user, password = _need("EMAIL_USER"), _need("EMAIL_PASSWORD")
    host = get_env("EMAIL_SMTP_HOST") or "smtp.gmail.com"
    port = int(get_env("EMAIL_SMTP_PORT") or 465)
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = title, user, get_env("EMAIL_TO") or user
    msg.set_content(text)
    ctx = ssl.create_default_context()
    if port == 465:
        with smtplib.SMTP_SSL(host, port, context=ctx, timeout=TIMEOUT) as smtp:
            smtp.login(user, password)
            smtp.send_message(msg)
    else:
        with smtplib.SMTP(host, port, timeout=TIMEOUT) as smtp:
            smtp.starttls(context=ctx)
            smtp.login(user, password)
            smtp.send_message(msg)


def _ntfy(text: str, title: str) -> None:
    server = (get_env("NTFY_SERVER") or "https://ntfy.sh").rstrip("/")
    if urlsplit(server).scheme != "https":
        raise UnsafeError("NTFY_SERVER phải là https")
    topic, token = get_env("NTFY_TOPIC"), get_env("NTFY_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    parts = chunks(text, 1500)                     # ntfy giới hạn 4096 byte, tiếng Việt 2–3 byte/ký tự
    for i, part in enumerate(parts):
        t = title if len(parts) == 1 else f"{title} ({i + 1}/{len(parts)})"
        _post(server, (topic, token), json={"topic": topic, "title": t, "message": part}, headers=headers)


def _discord(text: str, title: str) -> None:
    url = check_webhook(_need("DISCORD_WEBHOOK_URL"), "discord")
    for part in chunks(text, 1900):                # Discord giới hạn 2000 ký tự
        _post(url, (url,), json={"content": part})


def _slack(text: str, title: str) -> None:
    url = check_webhook(_need("SLACK_WEBHOOK_URL"), "slack")
    for part in chunks(text, 3500):
        _post(url, (url,), json={"text": part})


def teams_card(text: str) -> dict:
    """Adaptive Card: mỗi dòng một TextBlock (Teams không giữ xuống dòng đơn trong một TextBlock)."""
    body = []
    for i, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        block = {"type": "TextBlock", "text": line, "wrap": True, "spacing": "Small"}
        if i == 0:
            block.update(weight="Bolder", size="Medium")
        body.append(block)
    return {"type": "message", "attachments": [{
        "contentType": "application/vnd.microsoft.card.adaptive",
        "content": {"$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "type": "AdaptiveCard",
                    "version": "1.4", "body": body}}]}


def _teams(text: str, title: str) -> None:
    url = check_webhook(_need("TEAMS_WEBHOOK_URL"), "teams")
    for part in chunks(text, 8000):
        _post(url, (url,), json=teams_card(part))


def _whatsapp(text: str, title: str) -> None:
    phone, key = get_env("WHATSAPP_PHONE"), get_env("WHATSAPP_APIKEY")
    for part in chunks(text, 1000):
        r = requests.get("https://api.callmebot.com/whatsapp.php", timeout=TIMEOUT, allow_redirects=False,
                         params={"phone": phone, "text": part, "apikey": key})
        if not r.ok:
            raise RuntimeError(f"HTTP {r.status_code}: {redact(r.text[:200], key, phone)}")


def _telegram(text: str, title: str) -> None:
    token, chat_id = get_env("TELEGRAM_BOT_TOKEN"), get_env("TELEGRAM_CHAT_ID")
    for part in chunks(text, 4000):                # Telegram giới hạn 4096 ký tự
        _post(f"https://api.telegram.org/bot{token}/sendMessage", (token,), json={"chat_id": chat_id, "text": part})


# tên kênh → (biến .env bắt buộc, hàm gửi, biến bí mật cần che trong log)
CHANNELS: dict[str, tuple[tuple[str, ...], Callable[[str, str], None], tuple[str, ...]]] = {
    "email": (("EMAIL_USER", "EMAIL_PASSWORD"), _email, ("EMAIL_PASSWORD",)),
    "ntfy": (("NTFY_TOPIC",), _ntfy, ("NTFY_TOPIC", "NTFY_TOKEN")),
    "discord": (("DISCORD_WEBHOOK_URL",), _discord, ("DISCORD_WEBHOOK_URL",)),
    "slack": (("SLACK_WEBHOOK_URL",), _slack, ("SLACK_WEBHOOK_URL",)),
    "teams": (("TEAMS_WEBHOOK_URL",), _teams, ("TEAMS_WEBHOOK_URL",)),
    "whatsapp": (("WHATSAPP_PHONE", "WHATSAPP_APIKEY"), _whatsapp, ("WHATSAPP_APIKEY", "WHATSAPP_PHONE")),
    "telegram": (("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"), _telegram, ("TELEGRAM_BOT_TOKEN",)),
}


def configured() -> list[str]:
    return [name for name, (need, _, _) in CHANNELS.items() if all(get_env(v) for v in need)]


def send_each(text: str, title: str | None = None) -> dict[str, bool]:
    """Gửi qua từng kênh đã cấu hình; trả về {kênh: thành công?}."""
    title = title or (text.splitlines()[0][:120] if text else "StockAssistant")
    result = {}
    for name in configured():
        _, fn, secret_vars = CHANNELS[name]
        try:
            fn(text, title)
            result[name] = True
        except Exception as exc:  # noqa: BLE001 - kênh lỗi không làm dừng pipeline
            secrets = [get_env(v) for v in secret_vars]
            log.warning("Không gửi được qua %s: %s", name, redact(f"{type(exc).__name__}: {exc}", *secrets))
            result[name] = False
    return result


def send(text: str, title: str | None = None) -> bool:
    """True nếu ít nhất một kênh gửi được."""
    return any(send_each(text, title).values())
