from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.repositories import message_log_repo
from app.schemas.inbox import InboxMessage, InboxResult
from app.utils.phone import normalize_phone

router = APIRouter(prefix="/api/sms", tags=["sms"])

INBOX_LIMIT = 100


# TEST MODE ONLY: anyone who knows a phone number can read its messages.
# Before real users, replace the `phone` parameter with a verified session
# (OTP login) so people can only read their own conversation.
@router.get("/inbox", response_model=InboxResult)
def inbox(
    phone: str,
    after_id: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    number = normalize_phone(phone)
    if number is None:
        raise HTTPException(status_code=422, detail="Invalid phone number")

    if after_id == 0:
        # First load: the latest messages, oldest first.
        rows = message_log_repo.list_for_phone(db, number, limit=INBOX_LIMIT)
    else:
        rows = message_log_repo.list_since(db, number, after_id, INBOX_LIMIT)
    return InboxResult(messages=[InboxMessage.model_validate(row) for row in rows])
