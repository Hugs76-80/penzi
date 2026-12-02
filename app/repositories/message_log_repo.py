from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.message_log import Direction, MessageLog


def add(db: Session, phone: str, direction: Direction, text: str) -> MessageLog:
    entry = MessageLog(phone=phone, direction=direction.value, text=text)
    db.add(entry)
    db.flush()
    return entry


def list_for_phone(db: Session, phone: str, limit: int = 50) -> list[MessageLog]:
    newest_first = db.scalars(
        select(MessageLog)
        .where(MessageLog.phone == phone)
        .order_by(MessageLog.id.desc())
        .limit(limit)
    ).all()
    return list(reversed(newest_first))