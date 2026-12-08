from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.config import settings
from app.models.account import Account
from app.repositories import account_repo, session_repo
from app.utils import security


def start(db: Session, account: Account, now: datetime | None = None) -> str:
    """Sign an account in. Returns the token for the browser's cookie."""
    now = now or datetime.now(UTC)
    token = security.new_token()
    session_repo.create(
        db,
        account.id,
        security.hash_token(token),
        now + timedelta(days=settings.session_days),
    )
    return token


def account_for(db: Session, token: str, now: datetime | None = None) -> Account | None:
    """The account behind a token, or None if it is unknown, expired or signed out."""
    now = now or datetime.now(UTC)
    session = session_repo.get_valid(db, security.hash_token(token), now)
    if session is None:
        return None
    return account_repo.get_by_id(db, session.account_id)


def end(db: Session, token: str, now: datetime | None = None) -> None:
    now = now or datetime.now(UTC)
    session = session_repo.get_valid(db, security.hash_token(token), now)
    if session is not None:
        session_repo.revoke(db, session, now)
