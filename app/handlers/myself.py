from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.schemas.sms import Reply
from app.services import registration
from app.services.registration import (
    DESCRIPTION_MAX,
    DescriptionError,
    DescriptionOutcome,
)


def _message(outcome: DescriptionOutcome, code: str) -> str:
    error = outcome.error

    if error is None and outcome.user is not None:
        if outcome.was_complete:
            return templates.description_updated(code)
        return templates.registration_complete(code)

    if error == DescriptionError.NOT_REGISTERED:
        return templates.welcome(code)

    if error == DescriptionError.TOO_LONG:
        return templates.description_too_long(DESCRIPTION_MAX)

    if error == DescriptionError.INVALID_CHARACTERS:
        return templates.description_invalid_characters()

    return templates.description_format_error()


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    text = args[0] if args else ""
    outcome = registration.save_user_description(db, phone, text)
    return [Reply(to=phone, text=_message(outcome, settings.shortcode))]