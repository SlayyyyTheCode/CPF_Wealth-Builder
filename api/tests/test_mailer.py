import pytest

from app.core import mailer
from app.core.config import settings


class FakeSMTP:
    calls: list = []

    def __init__(self, host, port, **kw):
        FakeSMTP.calls = [("connect", host, port)]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def starttls(self, **kw):
        FakeSMTP.calls.append(("starttls",))

    def login(self, user, password):
        FakeSMTP.calls.append(("login", user))

    def send_message(self, msg):
        FakeSMTP.calls.append(("send", msg["To"], msg["From"]))


@pytest.fixture
def smtp(monkeypatch):
    for k, v in {"SMTP_HOST": "smtp.test", "SMTP_USER": "u", "SMTP_PASSWORD": "p",
                 "MAIL_FROM": "no-reply@app.test", "APP_BASE_URL": "https://web.test"}.items():
        monkeypatch.setattr(settings, k, v)
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSMTP)
    return FakeSMTP


@pytest.mark.parametrize("port,expected", [
    (587, ["connect", "starttls", "login", "send"]),  # encrypt before credentials
    (465, ["connect", "login", "send"]),              # already encrypted
])
def test_credentials_are_only_sent_over_tls(smtp, monkeypatch, port, expected):
    monkeypatch.setattr(settings, "SMTP_PORT", port)
    mailer.send_email("jane@example.com", "s", "b")
    assert [c[0] for c in smtp.calls] == expected
    assert smtp.calls[-1][1:] == ("jane@example.com", "no-reply@app.test")


def test_not_configured_without_a_public_url(smtp, monkeypatch):
    assert mailer.mail_configured()
    monkeypatch.setattr(settings, "APP_BASE_URL", "")
    assert not mailer.mail_configured()
