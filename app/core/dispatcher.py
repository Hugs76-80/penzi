from collections.abc import Callable

from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.core.parser import Command, parse
from app.handlers import details, match, myself, next_page, start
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
}

_NOT_BUILT = {
    Command.LOOKUP,
    Command.DESCRIBE,
    Command.YES,
}


def _route(db: Session, phone: str, text: str) -> list[Reply]:
    parsed = parse(text)
    handler = HANDLERS.get(parsed.command)
    if handler is not None:
        return handler(db, phone, parsed.args)
    if parsed.command in _NOT_BUILT:
        return [Reply(to=phone, text=templates.not_available_yet())]
    return [Reply(to=phone, text=templates.unknown_command(settings.shortcode))]


def dispatch(db: Session, phone: str, text: str) -> list[Reply]:
    """Log the message, route it, log every reply. Never commits: the endpoint does."""
    message_log_repo.add(db, phone, Direction.IN, text)
    replies = _route(db, phone, text)
    for reply in replies:
        message_log_repo.add(db, reply.to, Direction.OUT, reply.text)
    return replies
