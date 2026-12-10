import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db
from app.main import app
from app.repositories import message_log_repo
from tests.helpers import GATEWAY_HEADERS, web_client

PHONE = "254711111111"
SPOOF = "254722222222"
INCOMING = "/api/sms/incoming"
INBOX = "/api/sms/inbox"


@pytest.fixture
def client(db):
    """A browser that is not signed in and has no gateway secret."""
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def gateway(client):
    return TestClient(app, headers=GATEWAY_HEADERS)


# ---- website door ----

def test_a_signed_in_user_can_send_without_naming_a_phone(client, db):
    web = web_client(db, PHONE)
    r = web.post(INCOMING, json={"text": "PENZI"})
    assert r.status_code == 200
    assert r.json()["replies"]


def test_the_session_phone_wins_over_a_phone_in_the_body(client, db):
    web = web_client(db, PHONE)
    r = web.post(INCOMING, json={"from": SPOOF, "text": "PENZI"})
    assert r.status_code == 200
    assert SPOOF not in {reply["to"] for reply in r.json()["replies"]}
    assert message_log_repo.list_for_phone(db, SPOOF) == []
    assert message_log_repo.list_for_phone(db, PHONE)


def test_a_request_with_no_session_and_no_secret_is_refused(client):
    r = client.post(INCOMING, json={"from": PHONE, "text": "PENZI"})
    assert r.status_code == 401
    assert r.json()["detail"]["error"] == "NOT_SIGNED_IN"


def test_a_signed_out_browser_is_refused(client, db):
    web = web_client(db, PHONE)
    web.post("/api/auth/logout")
    r = web.post(INCOMING, json={"text": "PENZI"})
    assert r.status_code == 401


# ---- gateway door ----

def test_the_gateway_with_the_right_secret_names_the_sender(gateway, db):
    r = gateway.post(INCOMING, json={"from": "0711111111", "text": "PENZI"})
    assert r.status_code == 200
    assert message_log_repo.list_for_phone(db, PHONE)


def test_the_gateway_with_the_wrong_secret_is_refused(client, db):
    bad = TestClient(app, headers={"X-Gateway-Secret": "nope"})
    r = bad.post(INCOMING, json={"from": PHONE, "text": "PENZI"})
    assert r.status_code == 401
    assert r.json()["detail"]["error"] == "BAD_GATEWAY_SECRET"
    assert message_log_repo.list_for_phone(db, PHONE) == []


def test_the_gateway_door_is_closed_when_no_secret_is_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "gateway_secret", "")
    empty = TestClient(app, headers={"X-Gateway-Secret": ""})
    r = empty.post(INCOMING, json={"from": PHONE, "text": "PENZI"})
    assert r.status_code == 401


def test_the_gateway_must_name_a_sender(gateway):
    assert gateway.post(INCOMING, json={"text": "PENZI"}).status_code == 422


def test_the_gateway_cannot_use_an_invalid_sender(gateway):
    assert gateway.post(INCOMING, json={"from": "abc", "text": "PENZI"}).status_code == 422


# ---- inbox ----

def test_the_inbox_needs_a_session(client):
    r = client.get(INBOX)
    assert r.status_code == 401
    assert r.json()["detail"]["error"] == "NOT_SIGNED_IN"


def test_the_inbox_ignores_a_phone_in_the_query(client, gateway, db):
    gateway.post(INCOMING, json={"from": SPOOF, "text": "PENZI"})
    web = web_client(db, PHONE)
    r = web.get(INBOX, params={"phone": SPOOF})
    assert r.status_code == 200
    assert r.json() == {"messages": []}


def test_the_inbox_shows_the_signed_in_users_own_conversation(client, db):
    web = web_client(db, PHONE)
    web.post(INCOMING, json={"text": "PENZI"})
    messages = web.get(INBOX).json()["messages"]
    assert {m["direction"] for m in messages} == {"IN", "OUT"}


def test_a_negative_after_id_is_refused(client, db):
    web = web_client(db, PHONE)
    assert web.get(INBOX, params={"after_id": -1}).status_code == 422
