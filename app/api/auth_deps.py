"""Who is calling? Shared by every endpoint that needs to know."""
import hmac
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.account import Account
from app.services import sessions

COOKIE_NAME = "penzi_session"
GATEWAY_HEADER = "X-Gateway-Secret"


def not_signed_in() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail={"error": "NOT_SIGNED_IN", "message": "Sign in to continue."},
    )


def current_account(
    db: Session = Depends(get_db),
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> Account:
    account = sessions.account_for(db, token) if token else None
    if account is None:
        raise not_signed_in()
    return account


def gateway_secret_ok(given: str | None) -> bool:
    """True only if a secret is configured AND the caller sent the same one."""
    expected = settings.gateway_secret
    if not expected or given is None:
        return False
    return hmac.compare_digest(given.encode(), expected.encode())  # constant time
