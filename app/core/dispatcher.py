from collections.abc import Callable

from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.core.parser import Command, parse
from app.handlers import (
    describe,
    details,
    lookup,
    match,
    myself,
    next_page,
    start,
    welcome,
    yes,
)
from app.models.message_log import Direction
from app.repositories import message_log_repo
from app.schemas.sms import Reply

Handler = Callable[[Session, str, list[str]], list[Reply]]

HANDLERS: dict[Command, Handler] = {
    Command.START: start.handle,
    Command.DETAILS: details.handle,
    Command.MYSELF: myself.handle,
    Command.MATCH: match.handle,
    Command.NEXT: next_page.handle,
    Command.LOOKUP: lookup.handle,
    Command.DESCRIBE: describe.handle,
    Command.YES: yes.handle,
    Command.PENZI: welcome.handle,
}



def _route(db: Session, phone: str, text: str) -> list[Reply]:
    parsed = parse(text)
    handler = HANDLERS.get(parsed.command)
    if handler is not None:
        return handler(db, phone, parsed.args)
    return [Reply(to=phone, text=templates.unknown_command(settings.shortcode))]


def dispatch(db: Session, phone: str, text: str) -> list[Reply]:
    """Log the message, route it, log every reply. Never commits: the endpoint does."""
    message_log_repo.add(db, phone, Direction.IN, text)
    replies = _route(db, phone, text)
    for reply in replies:
        message_log_repo.add(db, reply.to, Direction.OUT, reply.text)
    return replies
