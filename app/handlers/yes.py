from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.handlers._contact_replies import error_text, profile_of
from app.schemas.sms import Reply
from app.services import contact


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    outcome = contact.accept(db, phone)
    if outcome.error is not None:
        return [Reply(to=phone, text=error_text(outcome.error, settings.shortcode))]

    accepter, requester = outcome.me, outcome.other
    details = templates.profile_details(profile_of(requester))
    return [
        # The person who said YES: the asker's details, plus a way to chat.
        Reply(to=phone, text=f"{details}\n{templates.whatsapp_line(requester.phone)}"),
        # The person who asked: told that it was accepted, with a link to chat.
        Reply(
            to=requester.phone,
            text=templates.accepted_notice(accepter.name, accepter.phone),
        ),
    ]