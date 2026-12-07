from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.handlers._contact_replies import error_text, first_name, profile_of
from app.schemas.sms import Reply
from app.services import contact


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    number = args[0] if args else ""
    outcome = contact.lookup(db, phone, number)
    code = settings.shortcode

    if outcome.error is not None:
        return [Reply(to=phone, text=error_text(outcome.error, code))]

    me, target = outcome.me, outcome.other
    replies = [Reply(to=phone, text=templates.profile_details(profile_of(target)))]
    if outcome.notify:
        notice = templates.interest_notice(
            first_name(target),
            first_name(me),
            me.age,
            me.county,
            me.gender,
            code,
        )
        replies.append(Reply(to=target.phone, text=notice))
    return replies
