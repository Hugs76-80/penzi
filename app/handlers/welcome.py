from sqlalchemy.orm import Session

from app.config import settings
from app.core import templates
from app.schemas.sms import Reply


def handle(db: Session, phone: str, args: list[str]) -> list[Reply]:
    """PENZI: say hello and explain how to register. Works for anyone."""
    return [Reply(to=phone, text=templates.welcome(settings.shortcode))]
