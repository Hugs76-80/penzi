from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.handlers import _match_replies as match_replies
from app.schemas.sms import Reply
from app.services import matching


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    code = settings.shortcode
    outcome = matching.search(db, phone, args)
    if outcome.error is not None:
        return [Reply(to=phone, text=match_replies.error_text(outcome.error, code))]
    if outcome.total == 0:
        return [Reply(to=phone, text=templates.no_matches(code))]
    count = templates.match_count(
        outcome.total, len(outcome.people), outcome.found_gender, code
    )
    return [
        Reply(to=phone, text=count),
        Reply(to=phone, text=match_replies.page_text(outcome, code)),
    ]