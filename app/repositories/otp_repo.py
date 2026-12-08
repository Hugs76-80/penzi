from datetime import datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.otp_code import OtpCode


def create(
    db: Session,
    phone: str,
    purpose: str,
    code_hash: str,
    now: datetime,
    expires_at: datetime,
) -> OtpCode:
    # created_at is set from `now` (not the database clock) so the rate
    # limits can be tested by passing in a pretend time.
    otp = OtpCode(
        phone=phone,
        purpose=purpose,
        code_hash=code_hash,
        expires_at=expires_at,
        created_at=now,
    )
    db.add(otp)
    db.flush()
    return otp


def latest(db: Session, phone: str, purpose: str) -> OtpCode | None:
    """Newest code for this phone and purpose, used or not."""
    return db.scalar(
        select(OtpCode)
        .where(OtpCode.phone == phone, OtpCode.purpose == purpose)
        .order_by(OtpCode.id.desc())
        .limit(1)
    )


def latest_open(db: Session, phone: str, purpose: str) -> OtpCode | None:
    """Newest code that has not been used yet."""
    return db.scalar(
        select(OtpCode)
        .where(
            OtpCode.phone == phone,
            OtpCode.purpose == purpose,
            OtpCode.used_at.is_(None),
        )
        .order_by(OtpCode.id.desc())
        .limit(1)
    )


def count_since(db: Session, phone: str, purpose: str, since: datetime) -> int:
    return db.scalar(
        select(func.count())
        .select_from(OtpCode)
        .where(
            OtpCode.phone == phone,
            OtpCode.purpose == purpose,
            OtpCode.created_at >= since,
        )
    )


def close_open(db: Session, phone: str, purpose: str, now: datetime) -> None:
    """Retire every unused code, so only the newest one can work."""
    db.execute(
        update(OtpCode)
        .where(
            OtpCode.phone == phone,
            OtpCode.purpose == purpose,
            OtpCode.used_at.is_(None),
        )
        .values(used_at=now)
    )
    db.flush()


def mark_used(db: Session, otp: OtpCode, now: datetime) -> None:
    otp.used_at = now
    db.flush()


def add_attempt(db: Session, otp: OtpCode) -> None:
    otp.attempts += 1
    db.flush()
