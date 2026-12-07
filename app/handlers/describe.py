from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.handlers._contact_replies import error_text, first_name
from app.schemas.sms import Reply
from app.services import contact
from app.services.contact import ContactError


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    number = args[0] if args else ""
    outcome = contact.describe(db, phone, number)

    if outcome.error == ContactError.NO_DESCRIPTION:
        text = templates.no_description(first_name(outcome.other))
    elif outcome.error is not None:
        text = error_text(outcome.error, settings.shortcode)
    else:
        other = outcome.other
        text = templates.description_reply(first_name(other), other.gender, other.description)
    return [Reply(to=phone, text=text)]
