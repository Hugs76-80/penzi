"""The single door for incoming messages. It first works out WHO is sending,
then hands the text to the dispatcher. Everything after that is unchanged."""
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.api.auth_deps import (
    COOKIE_NAME,
    GATEWAY_HEADER,
    gateway_secret_ok,
    not_signed_in,
)
from app.core.dispatcher import dispatch
from app.database import get_db
from app.schemas.sms import IncomingSMS, SMSResult
from app.services import sessions
from app.utils.phone import normalize_phone

router = APIRouter(prefix="/api/sms", tags=["sms"])


def _sender_phone(
    db: Session, sms: IncomingSMS, gateway_secret: str | None, token: str | None
) -> str:
    # Door 1: the SMS gateway. It must prove itself, then it names the sender.
    if gateway_secret is not None:
        if not gateway_secret_ok(gateway_secret):
            raise HTTPException(
                status_code=401,
                detail={"error": "BAD_GATEWAY_SECRET", "message": "Gateway secret rejected."},
            )
        phone = normalize_phone(sms.sender or "")
        if phone is None:
            raise HTTPException(status_code=422, detail="Invalid sender number")
        return phone

    # Door 2: the website. The sender is whoever is signed in, never what the
    # request claims, so nobody can send as another person.
    account = sessions.account_for(db, token) if token else None
    if account is None:
        raise not_signed_in()
    return account.phone


@router.post("/incoming", response_model=SMSResult)
def incoming_sms(
    sms: IncomingSMS,
    db: Session = Depends(get_db),
    gateway_secret: Annotated[str | None, Header(alias=GATEWAY_HEADER)] = None,
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
):
    phone = _sender_phone(db, sms, gateway_secret, token)
    try:
        replies = dispatch(db, phone, sms.text)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return SMSResult(replies=replies)
