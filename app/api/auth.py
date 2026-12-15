"""Web sign up and sign in. Codes go out by SMS (fake for now)."""
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.auth_deps import COOKIE_NAME, current_account
from app.config import settings
from app.core import templates
from app.database import get_db
from app.models.account import Account
from app.schemas.auth import (
    AccountOut,
    AuthConfig,
    CodeSent,
    GoogleCredential,
    GoogleEmail,
    MeOut,
    SigninRequest,
    SigninVerify,
    SignupRequest,
    SignupVerify,
)
from app.services import auth as auth_service
from app.services import google_auth, notify, sessions
from app.services.auth import AuthError, CodeOutcome, SignedIn
from app.services.otp import OtpError

router = APIRouter(prefix="/api/auth", tags=["auth"])

# error name -> (HTTP status, message shown to the user)
_ERRORS: dict[str, tuple[int, str]] = {
    "BAD_PHONE": (400, "Enter a valid Kenyan number, e.g. 0712 345 678."),
    "BAD_EMAIL": (400, "Enter a valid email address."),
    "ACCOUNT_EXISTS": (409, "An account already exists for this number. Sign in instead."),
    "NO_ACCOUNT": (404, "No account found. Sign up first."),
    "EMAIL_TAKEN": (409, "That email is already used by another account."),
    "TOO_SOON": (429, "Please wait a moment before asking for another code."),
    "TOO_MANY": (429, "Too many codes requested. Try again in an hour."),
    "NO_CODE": (400, "No active code. Ask for a new one."),
    "EXPIRED": (400, "That code has expired. Ask for a new one."),
    "TOO_MANY_ATTEMPTS": (429, "Too many wrong tries. Ask for a new code."),
    "WRONG_CODE": (400, "That code is wrong. Check the SMS and try again."),
    "BAD_GOOGLE": (400, "Google sign-in could not be checked. Tap the Google button again."),

 "PHONE_ACCOUNT": (
        409,
        "This email belongs to an account made with a phone code.Sign in with your number.",
        
    ),
    "GOOGLE_MISMATCH": (
        400,
        "That Google account uses a different email from your Penzi account.",
    ),
    "GOOGLE_TAKEN": (
        409,
        "That Google account is already connected to another Penzi account.",
    ),
}


def _fail(error: AuthError | OtpError, retry_after: int = 0) -> HTTPException:
    status, message = _ERRORS[error.value]
    detail: dict = {"error": error.value, "message": message}
    headers = None
    if retry_after:
        detail["retry_after"] = retry_after
        headers = {"Retry-After": str(retry_after)}
    return HTTPException(status_code=status, detail=detail, headers=headers)


def _code_response(db: Session, outcome: CodeOutcome) -> CodeSent:
    db.commit()
    if outcome.error is not None:
        raise _fail(outcome.error, outcome.retry_after)
    # Sent only after the code is safely saved.
    notify.send_sms(outcome.phone, templates.otp_sms(outcome.code, settings.otp_ttl_minutes))
    return CodeSent(resend_in=settings.otp_resend_seconds)


def _signed_in_response(db: Session, outcome: SignedIn, response: Response) -> AccountOut:

    db.commit()
    if outcome.error is not None:
        raise _fail(outcome.error)
    response.set_cookie(
        COOKIE_NAME,
        outcome.token,
        max_age=settings.session_days * 24 * 3600,
        httponly=True,  
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return AccountOut(phone=outcome.account.phone, email=outcome.account.email)


@router.post("/signup/request-code", response_model=CodeSent)
def signup_request_code(body: SignupRequest, db: Session = Depends(get_db)) -> CodeSent:
    return _code_response(db, auth_service.request_signup_code(db, body.phone, body.email))


@router.post("/signup/verify", response_model=AccountOut)
def signup_verify(
    body: SignupVerify, response: Response, db: Session = Depends(get_db)
) -> AccountOut:
    google = None
    if body.google_credential:
        google = google_auth.verify(body.google_credential)
        if google is None:
            raise _fail(AuthError.BAD_GOOGLE)
    outcome = auth_service.verify_signup(
        db, body.phone, body.code, body.email, google=google
    )
    result = _signed_in_response(db, outcome, response)
    notify.send_email(
        result.email,
        templates.welcome_email_subject(),
        templates.welcome_email_body(result.phone),
    )
    return result


@router.post("/signin/request-code", response_model=CodeSent)
def signin_request_code(body: SigninRequest, db: Session = Depends(get_db)) -> CodeSent:
    return _code_response(db, auth_service.request_signin_code(db, body.phone))


@router.post("/signin/verify", response_model=AccountOut)
def signin_verify(
    body: SigninVerify, response: Response, db: Session = Depends(get_db)
) -> AccountOut:
    outcome = auth_service.verify_signin(db, body.phone, body.code)
    return _signed_in_response(db, outcome, response)

@router.get("/config", response_model=AuthConfig)
def auth_config() -> AuthConfig:
    # The Client ID is public by design; the page needs it to draw the button.
    return AuthConfig(google_client_id=settings.google_client_id)


@router.post("/google/email", response_model=GoogleEmail)
def google_email(body: GoogleCredential) -> GoogleEmail:
    identity = google_auth.verify(body.credential)
    if identity is None:
        raise _fail(AuthError.BAD_GOOGLE)
    return GoogleEmail(email=identity.email)


@router.post("/google/signin", response_model=AccountOut)
def google_signin(
    body: GoogleCredential, response: Response, db: Session = Depends(get_db)
) -> AccountOut:
    identity = google_auth.verify(body.credential)
    if identity is None:
        raise _fail(AuthError.BAD_GOOGLE)
    outcome = auth_service.signin_with_google(db, identity)
    return _signed_in_response(db, outcome, response)



@router.post("/google/link", response_model=AccountOut)
def google_link(
    body: GoogleCredential,
    account: Account = Depends(current_account),
    db: Session = Depends(get_db),
) -> AccountOut:
    identity = google_auth.verify(body.credential)
    if identity is None:
        raise _fail(AuthError.BAD_GOOGLE)
    error = auth_service.link_google(db, account, identity)
    if error is not None:
        raise _fail(error)
    db.commit()
    return AccountOut(phone=account.phone, email=account.email)


@router.get("/me", response_model=MeOut)
def me(account: Account = Depends(current_account)) -> MeOut:
    return MeOut(
        phone=account.phone,
        email=account.email,
        google_linked=account.google_sub is not None,
    )

@router.post("/logout")
def logout(
    response: Response,
    db: Session = Depends(get_db),
    token: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> dict:
    if token:
        sessions.end(db, token)
        db.commit()
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}
