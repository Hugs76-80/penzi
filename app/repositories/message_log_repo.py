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

def list_since(
    db: Session, phone: str, after_id: int, limit: int = 100
) -> list[MessageLog]:
    """Messages for this phone newer than after_id, oldest first."""
    return list(
        db.scalars(
            select(MessageLog)
            .where(MessageLog.phone == phone, MessageLog.id > after_id)
            .order_by(MessageLog.id.asc())
            .limit(limit)
        ).all()
    )
