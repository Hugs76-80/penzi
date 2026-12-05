import pytest
from fastapi.testclient import TestClient

from app.database import get_db
from app.main import app
from app.repositories import message_log_repo


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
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