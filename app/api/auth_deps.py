"""'Who is signed in?' as a reusable dependency. Stage D uses it to lock the chat."""
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.account import Account
from app.services import sessions

COOKIE_NAME = "penzi_session"


def current_account(
    db: Session = Depends(get_db),
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> Account:
    account = sessions.account_for(db, token) if token else None
    if account is None:
        raise HTTPException(
            status_code=401,
            detail={"error": "NOT_SIGNED_IN", "message": "Sign in to continue."},
        )
    return account
