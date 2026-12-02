from collections.abc import Callable

from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.core.parser import Command, parse
from app.handlers import details, myself, start
from app.schemas.sms import Reply

Handler = Callable[[Session, str, list[str]], list[Reply]]

HANDLERS: dict[Command, Handler] = {
    Command.START: start.handle,
    Command.DETAILS: details.handle,
    Command.MYSELF: myself.handle,
}

_NOT_BUILT = {
    Command.MATCH,
    Command.NEXT,
    Command.LOOKUP,
    Command.DESCRIBE,
    Command.YES,
}


def dispatch(db: Session, phone: str, text: str) -> list[Reply]:
    """Route one message to its handler. Never commits: the endpoint does."""
    parsed = parse(text)
    handler = HANDLERS.get(parsed.command)
    if handler is not None:
        return handler(db, phone, parsed.args)
    if parsed.command in _NOT_BUILT:
        return [Reply(to=phone, text=templates.not_available_yet())]
    return [Reply(to=phone, text=templates.unknown_command(settings.shortcode))]