"""Sending SMS and email. Only the 'fake' backend exists for now: messages
are printed in the terminal and kept in `outbox` so tests can read them.
Onfon (SMS) and a real email service replace this later."""
from dataclasses import dataclass

from app.config import settings

OUTBOX_LIMIT = 100


@dataclass(frozen=True)
class Message:
    kind: str  # "sms" or "email"
    to: str
    subject: str
    text: str


outbox: list[Message] = []


def _deliver(message: Message, backend: str) -> None:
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
