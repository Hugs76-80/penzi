from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.match_session import MatchSession


def get_for_user(db: Session, user_id: int) -> MatchSession | None:
    return db.scalar(select(MatchSession).where(MatchSession.user_id == user_id))


def save_search(
    db: Session, user_id: int, min_age: int, max_age: int, place: str
) -> MatchSession:
    entry = get_for_user(db, user_id)
    if entry is None:
        entry = MatchSession(
            user_id=user_id,
            min_age=min_age,
            max_age=max_age,
            place=place,
            sent_count=0,
        )
        db.add(entry)
    else:
        entry.min_age = min_age
        entry.max_age = max_age
        entry.place = place
        entry.sent_count = 0
        entry.updated_at = func.now()  # refresh even if the search is identical
    db.flush()
    return entry


def record_sent(db: Session, entry: MatchSession, count: int) -> MatchSession:
    entry.sent_count += count
    db.flush()
    return entry