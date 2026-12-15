
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from sqlalchemy.orm import Session

from app.models.account import Account
from app.repositories import account_repo
from app.services import otp, sessions
from app.services.google_auth import GoogleIdentity
from app.services.otp import OtpError, Purpose

_PHONE_RE = re.compile(r"254[17][0-9]{8}")
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class AuthError(StrEnum):
    BAD_PHONE = "BAD_PHONE"
    BAD_EMAIL = "BAD_EMAIL"
    ACCOUNT_EXISTS = "ACCOUNT_EXISTS"  
    NO_ACCOUNT = "NO_ACCOUNT"  
    EMAIL_TAKEN = "EMAIL_TAKEN"

    BAD_GOOGLE = "BAD_GOOGLE" 

    PHONE_ACCOUNT = "PHONE_ACCOUNT"
    GOOGLE_MISMATCH = "GOOGLE_MISMATCH"
    GOOGLE_TAKEN = "GOOGLE_TAKEN"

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
    db: Session,
    raw_phone: str,
    code: str,
    raw_email: str,
    now: datetime | None = None,
    google: GoogleIdentity | None = None,
) -> SignedIn:
    phone = normalize_phone(raw_phone)
    if phone is None:
        return SignedIn(error=AuthError.BAD_PHONE)
    
    email = normalize_email(google.email if google else raw_email)
    if email is None:
        return SignedIn(error=AuthError.BAD_EMAIL)
   
    if account_repo.get_by_phone(db, phone) is not None:
        return SignedIn(error=AuthError.ACCOUNT_EXISTS)
    if account_repo.get_by_email(db, email) is not None:
        return SignedIn(error=AuthError.EMAIL_TAKEN)
    if google is not None and account_repo.get_by_google_sub(db, google.sub) is not None:
        return SignedIn(error=AuthError.ACCOUNT_EXISTS)

    error = otp.check(db, phone, Purpose.SIGNUP, code, now)
    if error is not None:
        return SignedIn(error=error)

    account = account_repo.create(db, phone, email)
    if google is not None:
        account.google_sub = google.sub
        account.email_verified = True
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

def signin_with_google(
    db: Session, google: GoogleIdentity, now: datetime | None = None
) -> SignedIn:
    account = account_repo.get_by_google_sub(db, google.sub)
    if account is None:
        # Google has just proved this person owns google.email, so it is safe
        # to say an account already exists for it (made with a phone code).
        email = normalize_email(google.email)
        if email is not None and account_repo.get_by_email(db, email) is not None:
            return SignedIn(error=AuthError.PHONE_ACCOUNT)
        return SignedIn(error=AuthError.NO_ACCOUNT)
    return SignedIn(account=account, token=sessions.start(db, account, now))

def link_google(
    db: Session, account: Account, google: GoogleIdentity
) -> AuthError | None:
    """A signed-in person connects Google. Two proofs are needed: the session
    proves the phone, and Google proves the email, which must be the account's."""
    if normalize_email(google.email) != account.email:
        return AuthError.GOOGLE_MISMATCH
    owner = account_repo.get_by_google_sub(db, google.sub)
    if owner is not None and owner.id != account.id:
        return AuthError.GOOGLE_TAKEN
    account.google_sub = google.sub
    account.email_verified = True
    return None