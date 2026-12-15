import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.database import get_db
from app.main import app
from app.models.otp_code import OtpCode
from app.services import notify
from app.services.auth import normalize_email, normalize_phone

PHONE = "254711111111"
OTHER_PHONE = "254722222222"
EMAIL = "john@example.com"

SIGNUP_REQUEST = "/api/auth/signup/request-code"
SIGNUP_VERIFY = "/api/auth/signup/verify"
SIGNIN_REQUEST = "/api/auth/signin/request-code"
SIGNIN_VERIFY = "/api/auth/signin/verify"
ME = "/api/auth/me"
LOGOUT = "/api/auth/logout"


@pytest.fixture(autouse=True)
def clean_outbox():
    notify.outbox.clear()
    yield
    notify.outbox.clear()


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def last_code() -> str:
    texts = [m.text for m in notify.outbox if m.kind == "sms"]
    return re.search(r"\b(\d{6})\b", texts[-1]).group(1)


def wrong_for(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def signup(client, phone=PHONE, email=EMAIL):
    client.post(SIGNUP_REQUEST, json={"phone": phone, "email": email})
    return client.post(
        SIGNUP_VERIFY, json={"phone": phone, "email": email, "code": last_code()}
    )


# ---- small pure functions ----

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("0711111111", "254711111111"),
        ("0711 111 111", "254711111111"),
        ("+254711111111", "254711111111"),
        ("254711111111", "254711111111"),
        ("711111111", "254711111111"),
        ("0111111111", "254111111111"),
    ],
)
def test_phone_formats_are_normalized(raw, expected):
    assert normalize_phone(raw) == expected


@pytest.mark.parametrize("raw", ["12345", "0211111111", "abcdefghij", ""])
def test_bad_phones_are_rejected(raw):
    assert normalize_phone(raw) is None


def test_an_email_is_trimmed_and_lowercased():
    assert normalize_email("  John@Example.com ") == "john@example.com"


@pytest.mark.parametrize("raw", ["nope", "a@b", "@x.com", "a b@c.com"])
def test_bad_emails_are_rejected(raw):
    assert normalize_email(raw) is None


# ---- sign up ----

def test_signup_request_sends_a_code_by_sms(client):
    r = client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    assert r.status_code == 200
    assert r.json() == {"ok": True, "resend_in": 60}
    assert len(notify.outbox) == 1
    assert notify.outbox[0].kind == "sms"
    assert notify.outbox[0].to == PHONE
    assert re.search(r"\b\d{6}\b", notify.outbox[0].text)


def test_local_number_formats_are_accepted(client):
    r = client.post(SIGNUP_REQUEST, json={"phone": "0711 111 111", "email": EMAIL})
    assert r.status_code == 200
    assert notify.outbox[-1].to == PHONE


def test_a_bad_phone_is_refused_and_nothing_is_sent(client):
    r = client.post(SIGNUP_REQUEST, json={"phone": "12345", "email": EMAIL})
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "BAD_PHONE"
    assert notify.outbox == []


def test_a_bad_email_is_refused_at_request_time(client):
    r = client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": "nope"})
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "BAD_EMAIL"
    assert notify.outbox == []


def test_a_number_with_an_account_cannot_sign_up_again(client):
    assert signup(client).status_code == 200
    r = client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": "new@example.com"})
    assert r.status_code == 409
    assert r.json()["detail"]["error"] == "ACCOUNT_EXISTS"


def test_an_email_used_by_another_account_is_refused(client):
    assert signup(client).status_code == 200
    r = client.post(SIGNUP_REQUEST, json={"phone": OTHER_PHONE, "email": EMAIL})
    assert r.status_code == 409
    assert r.json()["detail"]["error"] == "EMAIL_TAKEN"


def test_asking_for_a_second_code_too_soon_is_refused(client):
    client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    r = client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    assert r.status_code == 429
    assert r.json()["detail"]["error"] == "TOO_SOON"
    assert r.json()["detail"]["retry_after"] >= 1
    assert "retry-after" in r.headers
    assert len(notify.outbox) == 1


def test_signup_verify_creates_the_account_and_signs_in(client):
    r = signup(client)
    assert r.status_code == 200
    assert r.json() == {"phone": PHONE, "email": EMAIL}
    me = client.get(ME)
    assert me.status_code == 200
    assert me.json() == {"phone": PHONE, "email": EMAIL, "google_linked": False}


def test_the_session_cookie_is_http_only(client):
    cookie = signup(client).headers["set-cookie"].lower()
    assert "penzi_session=" in cookie
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def test_signup_sends_a_welcome_email(client):
    signup(client)
    emails = [m for m in notify.outbox if m.kind == "email"]
    assert len(emails) == 1
    assert emails[0].to == EMAIL
    assert emails[0].subject == "Welcome to Penzi"
    assert "start#" in emails[0].text


def test_the_email_is_stored_in_lowercase(client):
    signup(client, email="John@Example.com")
    assert client.get(ME).json()["email"] == "john@example.com"


def test_a_wrong_code_is_refused_and_signs_nobody_in(client):
    client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    bad = wrong_for(last_code())
    r = client.post(SIGNUP_VERIFY, json={"phone": PHONE, "email": EMAIL, "code": bad})
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "WRONG_CODE"
    assert client.get(ME).status_code == 401


def test_wrong_guesses_are_committed_not_rolled_back(client, db, monkeypatch):
    client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    bad = wrong_for(last_code())
    calls = []
    real_commit = db.commit

    def spy():
        calls.append(1)
        real_commit()

    monkeypatch.setattr(db, "commit", spy)
    client.post(SIGNUP_VERIFY, json={"phone": PHONE, "email": EMAIL, "code": bad})
    assert calls, "the endpoint must commit before it refuses a wrong code"
    assert db.scalar(select(OtpCode)).attempts == 1


def test_five_wrong_guesses_lock_the_code(client):
    client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    real = last_code()
    for _ in range(5):
        r = client.post(
            SIGNUP_VERIFY, json={"phone": PHONE, "email": EMAIL, "code": wrong_for(real)}
        )
        assert r.status_code == 400
    r = client.post(SIGNUP_VERIFY, json={"phone": PHONE, "email": EMAIL, "code": real})
    assert r.status_code == 429
    assert r.json()["detail"]["error"] == "TOO_MANY_ATTEMPTS"


def test_a_bad_email_at_verify_does_not_use_up_the_code(client):
    client.post(SIGNUP_REQUEST, json={"phone": PHONE, "email": EMAIL})
    code = last_code()
    r = client.post(SIGNUP_VERIFY, json={"phone": PHONE, "email": "nope", "code": code})
    assert r.json()["detail"]["error"] == "BAD_EMAIL"
    r = client.post(SIGNUP_VERIFY, json={"phone": PHONE, "email": EMAIL, "code": code})
    assert r.status_code == 200


def test_verifying_without_asking_for_a_code(client):
    r = client.post(SIGNUP_VERIFY, json={"phone": PHONE, "email": EMAIL, "code": "123456"})
    assert r.status_code == 400
    assert r.json()["detail"]["error"] == "NO_CODE"


# ---- sign in ----

def test_signin_for_an_unknown_number_is_refused_and_sends_nothing(client):
    r = client.post(SIGNIN_REQUEST, json={"phone": PHONE})
    assert r.status_code == 404
    assert r.json()["detail"]["message"] == "No account found. Sign up first."
    assert notify.outbox == []


def test_signin_verify_for_an_unknown_number_is_refused(client):
    r = client.post(SIGNIN_VERIFY, json={"phone": PHONE, "code": "123456"})
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "NO_ACCOUNT"


def test_a_returning_user_can_sign_back_in(client):
    signup(client)
    client.post(LOGOUT)
    assert client.get(ME).status_code == 401

    assert client.post(SIGNIN_REQUEST, json={"phone": "0711111111"}).status_code == 200
    r = client.post(SIGNIN_VERIFY, json={"phone": PHONE, "code": last_code()})
    assert r.status_code == 200
    assert r.json() == {"phone": PHONE, "email": EMAIL}
    assert client.get(ME).status_code == 200


def test_signin_with_a_wrong_code_is_refused(client):
    signup(client)
    client.post(LOGOUT)
    client.post(SIGNIN_REQUEST, json={"phone": PHONE})
    r = client.post(SIGNIN_VERIFY, json={"phone": PHONE, "code": wrong_for(last_code())})
    assert r.status_code == 400
    assert client.get(ME).status_code == 401


# ---- who am I / sign out ----

def test_me_needs_a_session(client):
    r = client.get(ME)
    assert r.status_code == 401
    assert r.json()["detail"]["error"] == "NOT_SIGNED_IN"


def test_logout_ends_the_session(client):
    signup(client)
    assert client.get(ME).status_code == 200
    assert client.post(LOGOUT).status_code == 200
    assert client.get(ME).status_code == 401


def test_a_made_up_cookie_is_not_a_session(client):
    client.cookies.set("penzi_session", "junk")
    assert client.get(ME).status_code == 401
