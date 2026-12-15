
import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage

from app.config import settings

log = logging.getLogger(__name__)

OUTBOX_LIMIT = 100


@dataclass(frozen=True)
class Message:
    kind: str  # "sms" or "email"
    to: str
    subject: str
    text: str


outbox: list[Message] = []


def _send_smtp(message: Message) -> None:
    mail = EmailMessage()
    mail["From"] = settings.mail_from or settings.smtp_user
    mail["To"] = message.to
    mail["Subject"] = message.subject
    mail.set_content(message.text)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(mail)


def _deliver(message: Message, backend: str) -> None:
    if backend == "smtp" and message.kind == "email":
        
        try:
            _send_smtp(message)
        except (OSError, smtplib.SMTPException):
            log.exception("Could not send email to %s", message.to)
        else:
            print(f"\n--- email sent to {message.to} ---", flush=True)
        return
    if backend != "fake":
        raise NotImplementedError(f"No {message.kind} backend called {backend!r} yet")
    outbox.append(message)
    del outbox[:-OUTBOX_LIMIT]
    print(
        f"\n--- fake {message.kind} to {message.to} ---\n"
        f"{message.subject + chr(10) if message.subject else ''}{message.text}\n---",
        flush=True,
    )


def send_sms(to: str, text: str) -> None:
    _deliver(Message("sms", to, "", text), settings.sms_gateway)


def send_email(to: str, subject: str, text: str) -> None:
    _deliver(Message("email", to, subject, text), settings.email_backend)