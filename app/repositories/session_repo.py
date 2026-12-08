from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.web_session import WebSession


def create(db: Session, account_id: int, token_hash: str, expires_at: datetime) -> WebSession:
    session = WebSession(account_id=account_id, token_hash=token_hash, expires_at=expires_at)
    db.add(session)
    db.flush()
    return session


def get_valid(db: Session, token_hash: str, now: datetime) -> WebSession | None:
    """A session that exists, has not expired and has not been signed out."""
    return db.scalar(
        select(WebSession).where(
            WebSession.token_hash == token_hash,
            WebSession.revoked_at.is_(None),
            WebSession.expires_at > now,
        )
    )


def revoke(db: Session, session: WebSession, now: datetime) -> None:
    session.revoked_at = now
    db.flush()
