import smtplib
from typing import ClassVar

from app.config import settings
from app.services import notify


class FakeSMTP:
    

    sent: ClassVar[list] = []
    login_error: ClassVar[Exception | None] = None

    def __init__(self, host, port, timeout=None):
        self.host = host
        self.port = port
        self.tls = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self):
        self.tls = True

    def login(self, user, password):
        if FakeSMTP.login_error:
            raise FakeSMTP.login_error
        self.user = user

    def send_message(self, mail):
        FakeSMTP.sent.append((self, mail))


def _use_smtp(monkeypatch):
    FakeSMTP.sent = []
    FakeSMTP.login_error = None
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(settings, "email_backend", "smtp")
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_user", "penzi@example.com")
    monkeypatch.setattr(settings, "smtp_password", "secret")
    monkeypatch.setattr(settings, "mail_from", "")


def test_smtp_email_is_sent_over_tls_from_the_smtp_user(monkeypatch):
    _use_smtp(monkeypatch)
    notify.send_email("mary@example.com", "Welcome to Penzi", "Karibu")
    assert len(FakeSMTP.sent) == 1
    server, mail = FakeSMTP.sent[0]
    assert server.tls is True
    assert server.user == "penzi@example.com"
    assert mail["To"] == "mary@example.com"
    assert mail["From"] == "penzi@example.com"
    assert mail["Subject"] == "Welcome to Penzi"
    assert "Karibu" in mail.get_content()


def test_a_failed_email_does_not_raise(monkeypatch):
    _use_smtp(monkeypatch)
    FakeSMTP.login_error = smtplib.SMTPAuthenticationError(535, b"bad password")
    notify.send_email("mary@example.com", "Welcome to Penzi", "Karibu")
    assert FakeSMTP.sent == []


def test_the_fake_backend_still_fills_the_outbox(monkeypatch):
    monkeypatch.setattr(settings, "email_backend", "fake")
    notify.outbox.clear()
    notify.send_email("mary@example.com", "Hi", "Body")
    assert notify.outbox[-1].to == "mary@example.com"