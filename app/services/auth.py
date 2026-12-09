"""Rules for web sign up and sign in. No web, no sending: the endpoint
sends the SMS and sets the cookie."""
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from sqlalchemy.orm import Session

from app.models.account import Account
from app.repositories import account_repo
from app.services import otp, sessions
from app.services.otp import OtpError, Purpose

_PHONE_RE = re.compile(r"254[17][0-9]{8}")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class AuthError(StrEnum):
    BAD_PHONE = "BAD_PHONE"
    BAD_EMAIL = "BAD_EMAIL"
    ACCOUNT_EXISTS = "ACCOUNT_EXISTS"  # signing up with a number already in use
    NO_ACCOUNT = "NO_ACCOUNT"  # signing in with a number that never signed up
    EMAIL_TAKEN = "EMAIL_TAKEN"


@dataclass(frozen=True)
class CodeOutcome:
    error: AuthError | OtpError | None = None
    phone: str = ""
    code: str | None = None
    retry_after: int = 0


@dataclass(frozen=True)
class SignedIn:
    error: AuthError | OtpError | None = None
    account: Account | None = None
    token: str | None = None


def normalize_phone(raw: str) -> str | None:
    """0712345678, +254712345678, 712345678 -> 254712345678. None if invalid."""
    digits = re.sub(r"[\s\-()]", "", raw or "")
    digits = digits.removeprefix("+")
    if not digits.isdigit():
        return None
    if digits.startswith("0"):
        digits = "254" + digits[1:]
    elif len(digits) == 9:
        digits = "254" + digits
    return digits if _PHONE_RE.fullmatch(digits) else None


def normalize_email(raw: str) -> str | None:
    email = (raw or "").strip().lower()
    if len(email) > 254 or not _EMAIL_RE.fullmatch(email):
        return None
    return email


def request_signup_code(
    db: Session, raw_phone: str, raw_email: str, now: datetime | None = None
) -> CodeOutcome:
    phone = normalize_phone(raw_phone)
    if phone is None:
        return CodeOutcome(error=AuthError.BAD_PHONE)
    email = normalize_email(raw_email)
    if email is None:
        return CodeOutcome(error=AuthError.BAD_EMAIL)
    if account_repo.get_by_phone(db, phone) is not None:
        return CodeOutcome(error=AuthError.ACCOUNT_EXISTS)
    if account_repo.get_by_email(db, email) is not None:
        return CodeOutcome(error=AuthError.EMAIL_TAKEN)
    return _issue(db, phone, Purpose.SIGNUP, now)


def request_signin_code(
    db: Session, raw_phone: str, now: datetime | None = None
) -> CodeOutcome:
    phone = normalize_phone(raw_phone)
    if phone is None:
        return CodeOutcome(error=AuthError.BAD_PHONE)
    if account_repo.get_by_phone(db, phone) is None:
        return CodeOutcome(error=AuthError.NO_ACCOUNT)
    return _issue(db, phone, Purpose.SIGNIN, now)


def _issue(db: Session, phone: str, purpose: Purpose, now: datetime | None) -> CodeOutcome:
    issued = otp.issue(db, phone, purpose, now)
    if issued.error is not None:
        return CodeOutcome(error=issued.error, phone=phone, retry_after=issued.retry_after)
    return CodeOutcome(phone=phone, code=issued.code)


def verify_signup(
    db: Session, raw_phone: str, code: str, raw_email: str, now: datetime | None = None
) -> SignedIn:
    phone = normalize_phone(raw_phone)
    if phone is None:
        return SignedIn(error=AuthError.BAD_PHONE)
    email = normalize_email(raw_email)
    if email is None:
        return SignedIn(error=AuthError.BAD_EMAIL)
    # Every check that does not need the code comes BEFORE the code is used up,
    # so a typo in the email never costs the user their code.
    if account_repo.get_by_phone(db, phone) is not None:
        return SignedIn(error=AuthError.ACCOUNT_EXISTS)
    if account_repo.get_by_email(db, email) is not None:
        return SignedIn(error=AuthError.EMAIL_TAKEN)

    error = otp.check(db, phone, Purpose.SIGNUP, code, now)
    if error is not None:
        return SignedIn(error=error)

    account = account_repo.create(db, phone, email)
    return SignedIn(account=account, token=sessions.start(db, account, now))


def verify_signin(
    db: Session, raw_phone: str, code: str, now: datetime | None = None
) -> SignedIn:
    phone = normalize_phone(raw_phone)
    if phone is None:
        return SignedIn(error=AuthError.BAD_PHONE)
    account = account_repo.get_by_phone(db, phone)
    if account is None:
        return SignedIn(error=AuthError.NO_ACCOUNT)

    error = otp.check(db, phone, Purpose.SIGNIN, code, now)
    if error is not None:
        return SignedIn(error=error)
    return SignedIn(account=account, token=sessions.start(db, account, now))
