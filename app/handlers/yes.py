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
    return [Reply(to=phone, text=templates.profile_details(profile_of(outcome.other)))]
