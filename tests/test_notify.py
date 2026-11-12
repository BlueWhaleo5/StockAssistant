"""Kênh thông báo: chỉ gửi tới đúng dịch vụ, cắt tin dài đúng, kênh lỗi không làm hỏng kênh khác, không lộ bí mật."""
import pytest

from src.notify import channels
from src.utils.safety import UnsafeError

ALL_VARS = [v for need, _, secret in channels.CHANNELS.values() for v in (*need, *secret)] + [
    "EMAIL_TO", "EMAIL_SMTP_HOST", "EMAIL_SMTP_PORT", "NTFY_SERVER"]


@pytest.fixture
def env(monkeypatch):
    for v in ALL_VARS:
        monkeypatch.delenv(v, raising=False)
    return monkeypatch


class _Resp:
    def __init__(self, ok=True, status=200, text="ok"):
        self.ok, self.status_code, self.text = ok, status, text


@pytest.mark.parametrize("url,service", [
    ("https://hooks.slack.com/services/T0/B0/xyz", "slack"),
    ("https://discord.com/api/webhooks/1/abc", "discord"),
    ("https://prod-12.southeastasia.logic.azure.com:443/workflows/abc/triggers/manual/paths/invoke?sig=x", "teams"),
    ("https://default123.ab.environment.api.powerplatform.com/powerautomate/automations/direct/x", "teams"),
])
def test_webhook_accepts_service_hosts(url, service):
    assert channels.check_webhook(url, service) == url


@pytest.mark.parametrize("url,service", [
    ("http://hooks.slack.com/services/T0/B0/xyz", "slack"),                 # không HTTPS
    ("https://hooks.slack.com.evil.example/services/x", "slack"),           # tên miền giả
    ("https://evilhooks.slack.com.example.org/x", "slack"),
    ("https://discord.com/api/webhooks/1/abc", "slack"),                    # nhầm dịch vụ
    ("https://notlogic.azure.com.attacker.io/x", "teams"),
])
def test_webhook_rejects_other_hosts(url, service):
    with pytest.raises(UnsafeError):
        channels.check_webhook(url, service)


def test_chunks_split_on_lines_and_hard_cut():
    text = "\n".join(f"dòng {i:02d}" for i in range(10))                   # mỗi dòng 7 ký tự
    parts = channels.chunks(text, 20)
    assert all(len(p) <= 20 for p in parts)
    assert "\n".join(parts) == text
    long = channels.chunks("x" * 45, 20)
    assert [len(p) for p in long] == [20, 20, 5]
    assert channels.chunks("", 10) == [""]


def test_teams_card_one_block_per_line():
    card = channels.teams_card("Tiêu đề\n\ndòng 1\ndòng 2")
    body = card["attachments"][0]["content"]["body"]
    assert [b["text"] for b in body] == ["Tiêu đề", "dòng 1", "dòng 2"]
    assert body[0]["weight"] == "Bolder"


def test_configured_only_complete_channels(env):
    assert channels.configured() == []
    env.setenv("EMAIL_USER", "a@gmail.com")                                 # thiếu mật khẩu → chưa đủ
    env.setenv("NTFY_TOPIC", "sa-topic-123")
    env.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.com/services/T/B/x")
    assert channels.configured() == ["ntfy", "slack"]


def test_send_each_isolates_failures_and_redacts(env, monkeypatch):
    secret_url = "https://hooks.slack.com/services/T/B/SECRET123"
    env.setenv("SLACK_WEBHOOK_URL", secret_url)
    env.setenv("NTFY_TOPIC", "sa-topic-123")
    sent, warnings = [], []

    def fake_post(url, **kw):
        sent.append((url, kw["json"]))
        assert kw["allow_redirects"] is False
        if "slack" in url:
            raise ConnectionError(f"cannot reach {url}")
        return _Resp()

    monkeypatch.setattr(channels.requests, "post", fake_post)
    monkeypatch.setattr(channels.log, "warning", lambda msg, *a: warnings.append(msg % a))
    result = channels.send_each("Tiêu đề\nnội dung")
    assert result == {"ntfy": True, "slack": False}
    assert channels.send("x") is True                                      # một kênh được là đủ
    ntfy = next(j for u, j in sent if u == "https://ntfy.sh")
    assert ntfy == {"topic": "sa-topic-123", "title": "Tiêu đề", "message": "Tiêu đề\nnội dung"}
    assert warnings and all("SECRET123" not in w for w in warnings)


def test_bad_webhook_never_sent(env, monkeypatch):
    env.setenv("DISCORD_WEBHOOK_URL", "https://discord.example.net/api/webhooks/1/abc")
    monkeypatch.setattr(channels.requests, "post", lambda *a, **k: pytest.fail("không được gửi"))
    assert channels.send_each("x") == {"discord": False}


def test_ntfy_requires_https(env, monkeypatch):
    env.setenv("NTFY_TOPIC", "t")
    env.setenv("NTFY_SERVER", "http://ntfy.example.org")
    monkeypatch.setattr(channels.requests, "post", lambda *a, **k: pytest.fail("không được gửi"))
    assert channels.send_each("x") == {"ntfy": False}


def test_email_uses_tls(env, monkeypatch):
    env.setenv("EMAIL_USER", "me@gmail.com")
    env.setenv("EMAIL_PASSWORD", "app-pass")
    calls = {}

    class FakeSMTP:
        def __init__(self, host, port, context=None, timeout=None):
            calls["conn"] = (host, port, context is not None)

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def login(self, user, password):
            calls["login"] = (user, password)

        def send_message(self, msg):
            calls["msg"] = (msg["To"], msg["Subject"], msg.get_content().strip())

    monkeypatch.setattr(channels.smtplib, "SMTP_SSL", FakeSMTP)
    assert channels.send_each("Báo cáo\nchi tiết") == {"email": True}
    assert calls["conn"] == ("smtp.gmail.com", 465, True)
    assert calls["msg"] == ("me@gmail.com", "Báo cáo", "Báo cáo\nchi tiết")
