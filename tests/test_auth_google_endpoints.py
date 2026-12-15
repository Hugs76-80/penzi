

import re

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db
from app.main import app
from app.services import google_auth, notify
from app.services.google_auth import GoogleIdentity

PHONE = "254711111111"
OTHER_PHONE = "254722222222"
TYPED_EMAIL = "typed@example.com"
GOOGLE_EMAIL = "mary@gmail.com"
GOOD_TOKEN = "good-token"
GOOGLE_LINK = "/api/auth/google/link"
CONFIG = "/api/auth/config"
GOOGLE_EMAIL_URL = "/api/auth/google/email"
GOOGLE_SIGNIN = "/api/auth/google/signin"
SIGNUP_REQUEST = "/api/auth/signup/request-code"
SIGNUP_VERIFY = "/api/auth/signup/verify"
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


def use_google(monkeypatch, sub="g-111", email=GOOGLE_EMAIL):
    """Stand in for Google: only GOOD_TOKEN is accepted, as this person."""

    def fake_verify(credential):
        if credential != GOOD_TOKEN:
            return None
        return GoogleIdentity(sub=sub, email=email)

    monkeypatch.setattr(google_auth, "verify", fake_verify)


def last_code() -> str:
    texts = [m.text for m in notify.outbox if m.kind == "sms"]
    return re.search(r"\b(\d{6})\b", texts[-1]).group(1)


def signup_with_google(client, phone=PHONE, credential=GOOD_TOKEN):
    client.post(SIGNUP_REQUEST, json={"phone": phone, "email": TYPED_EMAIL})
    return client.post(
        SIGNUP_VERIFY,
        json={
            "phone": phone,
            "email": TYPED_EMAIL,
            "code": last_code(),
            "google_credential": credential,
        },
    )


def signup_typed(client, phone=PHONE, email=TYPED_EMAIL):
    client.post(SIGNUP_REQUEST, json={"phone": phone, "email": email})
    return client.post(
        SIGNUP_VERIFY, json={"phone": phone, "email": email, "code": last_code()}
    )





def test_config_gives_the_page_the_public_client_id(client, monkeypatch):
    monkeypatch.setattr(settings, "google_client_id", "abc.apps.googleusercontent.com")
    reply = client.get(CONFIG)
    assert reply.status_code == 200
    assert reply.json() == {"google_client_id": "abc.apps.googleusercontent.com"}





def test_google_email_returns_the_confirmed_address(client, monkeypatch):
    use_google(monkeypatch)
    reply = client.post(GOOGLE_EMAIL_URL, json={"credential": GOOD_TOKEN})
    assert reply.status_code == 200
    assert reply.json() == {"email": GOOGLE_EMAIL}


def test_google_email_refuses_a_bad_token(client, monkeypatch):
    use_google(monkeypatch)
    reply = client.post(GOOGLE_EMAIL_URL, json={"credential": "forged"})
    assert reply.status_code == 400
    assert "BAD_GOOGLE" in reply.text





def test_signup_with_google_uses_the_confirmed_google_email(client, monkeypatch):
    use_google(monkeypatch)
    reply = signup_with_google(client)
    assert reply.status_code == 200
    assert reply.json() == {"phone": PHONE, "email": GOOGLE_EMAIL}
    assert client.get(ME).json() == {
        "phone": PHONE,
        "email": GOOGLE_EMAIL,
        "google_linked": True,
    }
    assert len([m for m in notify.outbox if m.kind == "email"]) == 1  # welcome email


def test_signup_with_a_bad_google_token_creates_nothing(client, monkeypatch):
    use_google(monkeypatch)
    reply = signup_with_google(client, credential="forged")
    assert reply.status_code == 400
    assert "BAD_GOOGLE" in reply.text
    assert client.get(ME).status_code != 200  # no account, no session





def test_google_signin_finds_the_account_made_with_google(client, monkeypatch):
    use_google(monkeypatch)
    signup_with_google(client)
    client.post(LOGOUT)
    assert client.get(ME).status_code != 200  # really signed out

    reply = client.post(GOOGLE_SIGNIN, json={"credential": GOOD_TOKEN})
    assert reply.status_code == 200
    assert client.get(ME).json()["phone"] == PHONE


def test_google_signin_refuses_an_unknown_google_person(client, monkeypatch):
    use_google(monkeypatch, sub="g-unknown")
    reply = client.post(GOOGLE_SIGNIN, json={"credential": GOOD_TOKEN})
    assert 400 <= reply.status_code < 500
    assert client.get(ME).status_code != 200


def test_google_signin_refuses_a_forged_token(client, monkeypatch):
    use_google(monkeypatch)
    reply = client.post(GOOGLE_SIGNIN, json={"credential": "forged"})
    assert reply.status_code == 400
    assert "BAD_GOOGLE" in reply.text


def test_google_cannot_enter_an_account_made_with_a_typed_email(client, monkeypatch):
    signup_typed(client, email=GOOGLE_EMAIL)  # typed, never confirmed by Google
    client.post(LOGOUT)

    use_google(monkeypatch, sub="g-attacker-or-victim", email=GOOGLE_EMAIL)
    reply = client.post(GOOGLE_SIGNIN, json={"credential": GOOD_TOKEN})
    assert 400 <= reply.status_code < 500  # same email, but no Google link
    assert client.get(ME).status_code != 200


    # ---- F3: clearer refusal and "Connect Google" ----


def test_google_signin_says_when_the_email_has_a_phone_account(client, monkeypatch):
    signup_typed(client, email=GOOGLE_EMAIL)
    client.post(LOGOUT)
    use_google(monkeypatch, sub="g-9", email=GOOGLE_EMAIL)
    reply = client.post(GOOGLE_SIGNIN, json={"credential": GOOD_TOKEN})
    assert reply.status_code == 409
    assert "phone code" in reply.text


def test_a_signed_in_person_can_connect_google_with_the_same_email(client, monkeypatch):
    signup_typed(client, email=GOOGLE_EMAIL)
    assert client.get(ME).json()["google_linked"] is False

    use_google(monkeypatch, sub="g-1", email=GOOGLE_EMAIL)
    assert client.post(GOOGLE_LINK, json={"credential": GOOD_TOKEN}).status_code == 200
    assert client.get(ME).json()["google_linked"] is True

    client.post(LOGOUT)
    assert client.post(GOOGLE_SIGNIN, json={"credential": GOOD_TOKEN}).status_code == 200


def test_connect_google_refuses_a_different_email(client, monkeypatch):
    signup_typed(client)  # typed@example.com
    use_google(monkeypatch, sub="g-2", email=GOOGLE_EMAIL)
    reply = client.post(GOOGLE_LINK, json={"credential": GOOD_TOKEN})
    assert reply.status_code == 400
    assert client.get(ME).json()["google_linked"] is False


def test_connect_google_needs_a_signed_in_session(client, monkeypatch):
    use_google(monkeypatch)
    reply = client.post(GOOGLE_LINK, json={"credential": GOOD_TOKEN})
    assert reply.status_code == 401


def test_connect_google_refuses_a_google_id_already_in_use(client, monkeypatch):
    use_google(monkeypatch, sub="g-4", email=GOOGLE_EMAIL)
    signup_with_google(client)  # the first account owns g-4
    client.post(LOGOUT)

    signup_typed(client, phone=OTHER_PHONE, email="other@example.com")
    use_google(monkeypatch, sub="g-4", email="other@example.com")
    reply = client.post(GOOGLE_LINK, json={"credential": GOOD_TOKEN})
    assert reply.status_code == 409