from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from math import ceil

from sqlalchemy.orm import Session

from app.config import settings
from app.repositories import otp_repo
from app.utils import security


class Purpose(StrEnum):
    SIGNUP = "SIGNUP"
    SIGNIN = "SIGNIN"


class OtpError(StrEnum):
    TOO_SOON = "TOO_SOON"  # asked for another code within the resend wait
    TOO_MANY = "TOO_MANY"  # too many codes requested this hour
    NO_CODE = "NO_CODE"  # no unused code for this phone and purpose
    EXPIRED = "EXPIRED"
    TOO_MANY_ATTEMPTS = "TOO_MANY_ATTEMPTS"  # too many wrong guesses
    WRONG_CODE = "WRONG_CODE"


@dataclass(frozen=True)
class IssueOutcome:
    error: OtpError | None = None
    code: str | None = None  # plain code: the caller sends it, we never store it
    retry_after: int = 0  # seconds, for TOO_SOON


def issue(
    db: Session, phone: str, purpose: Purpose, now: datetime | None = None
) -> IssueOutcome:
    """Create a fresh code, unless this phone is asking too often."""
    now = now or datetime.now(UTC)

    last = otp_repo.latest(db, phone, purpose.value)
    if last is not None:
        wait = settings.otp_resend_seconds - (now - last.created_at).total_seconds()
        if wait > 0:
            return IssueOutcome(error=OtpError.TOO_SOON, retry_after=ceil(wait))

    recent = otp_repo.count_since(db, phone, purpose.value, now - timedelta(hours=1))
    if recent >= settings.otp_max_per_hour:
        return IssueOutcome(error=OtpError.TOO_MANY)

    otp_repo.close_open(db, phone, purpose.value, now)
    code = security.generate_code()
    otp_repo.create(
        db,
        phone,
        purpose.value,
        security.hash_code(phone, purpose.value, code),
        now,
        now + timedelta(minutes=settings.otp_ttl_minutes),
    )
    return IssueOutcome(code=code)


def check(
    db: Session, phone: str, purpose: Purpose, code: str, now: datetime | None = None
) -> OtpError | None:
    """None means the code is right (and is now used up)."""
    now = now or datetime.now(UTC)

    otp = otp_repo.latest_open(db, phone, purpose.value)
    if otp is None:
        return OtpError.NO_CODE
    if otp.expires_at <= now:
        return OtpError.EXPIRED
    if otp.attempts >= settings.otp_max_attempts:
        return OtpError.TOO_MANY_ATTEMPTS

    candidate = security.hash_code(phone, purpose.value, code.strip())
    if security.codes_match(otp.code_hash, candidate):
        otp_repo.mark_used(db, otp, now)
        return None

    otp_repo.add_attempt(db, otp)
    return OtpError.WRONG_CODE
