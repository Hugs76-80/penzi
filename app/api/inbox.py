from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.auth_deps import current_account
from app.database import get_db
from app.models.account import Account
from app.repositories import message_log_repo
from app.schemas.inbox import InboxMessage, InboxResult

router = APIRouter(prefix="/api/sms", tags=["sms"])

INBOX_LIMIT = 100


@router.get("/inbox", response_model=InboxResult)
def inbox(
    after_id: int = Query(0, ge=0),
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
):
    """The signed-in person's own conversation, and nobody else's."""
    number = account.phone

    if after_id == 0:
        # First load: the latest messages, oldest first.
        rows = message_log_repo.list_for_phone(db, number, limit=INBOX_LIMIT)
    else:
        rows = message_log_repo.list_since(db, number, after_id, INBOX_LIMIT)
    return InboxResult(messages=[InboxMessage.model_validate(row) for row in rows])
