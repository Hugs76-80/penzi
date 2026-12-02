from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.dispatcher import dispatch
from app.database import get_db
from app.schemas.sms import IncomingSMS, SMSResult
from app.utils.phone import normalize_phone

router = APIRouter(prefix="/api/sms", tags=["sms"])


@router.post("/incoming", response_model=SMSResult)
def incoming_sms(sms: IncomingSMS, db: Session = Depends(get_db)):
    phone = normalize_phone(sms.sender)
    if phone is None:
        raise HTTPException(status_code=422, detail="Invalid sender number")
    try:
        replies = dispatch(db, phone, sms.text)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return SMSResult(replies=replies)
