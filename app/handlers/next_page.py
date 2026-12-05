from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.handlers import _match_replies as match_replies
from app.schemas.sms import Reply
from app.services import matching


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    code = settings.shortcode
    outcome = matching.next_page(db, phone)
    if outcome.error is not None:
        return [Reply(to=phone, text=match_replies.error_text(outcome.error, code))]
    if not outcome.people:
        return [Reply(to=phone, text=templates.no_more_matches(code))]
    return [Reply(to=phone, text=match_replies.page_text(outcome, code))]