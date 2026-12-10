import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.repositories import message_log_repo
from tests.helpers import GATEWAY_HEADERS, ME, add_searcher, add_women


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app, headers=GATEWAY_HEADERS)
    app.dependency_overrides.clear()


def post(client, sender, text):
    return client.post("/api/sms/incoming", json={"from": sender, "text": text})


def test_registration_journey_over_http(client):
    messages = [
        "start#Jamal Jalang'o#29#Male#Mombasa#Bamburi",
        "details#graduate#accountant#divorced#muslim#somali",
        "MYSELF tall, dark and handsome",
    ]
    for text in messages:
        response = post(client, "0712345678", text)
        assert response.status_code == 200
        replies = response.json()["replies"]
        assert len(replies) == 1
        assert replies[0]["to"] == "254712345678"


def test_search_and_next_over_http(client, db):
    add_searcher(db)
    add_women(db, 5)
    first = post(client, "0711111111", "match#26-30#Nairobi").json()["replies"]
    second = post(client, "0711111111", "NEXT").json()["replies"]
    assert [len(first), len(second)] == [2, 1]
    assert {r["to"] for r in first + second} == {ME}


def test_endpoint_logs_under_the_normalised_number(client, db):
    post(client, "0712345678", "hello there")
    rows = message_log_repo.list_for_phone(db, "254712345678")
    assert [r.direction for r in rows] == ["IN", "OUT"]


def test_unreadable_sender_is_rejected(client):
    assert post(client, "abc", "start#a#30#Male#b#c").status_code == 422


def test_missing_text_is_rejected(client):
    response = client.post("/api/sms/incoming", json={"from": "0712345678"})
    assert response.status_code == 422


def test_overlong_text_is_rejected(client):
    assert post(client, "0712345678", "x" * 1001).status_code == 422
