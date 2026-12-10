import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.core import templates
from app.database import get_db
from app.handlers._contact_replies import first_name
from app.main import app
from app.models.user import RegistrationStage
from tests.helpers import GATEWAY_HEADERS, ME, add_user, web_client


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app, headers=GATEWAY_HEADERS)
    app.dependency_overrides.clear()


def post(client, sender, text):
    return client.post("/api/sms/incoming", json={"from": sender, "text": text})


def inbox(client, phone, after_id=0):
    # Each phone gets its own signed-in browser, like a real person.
    db = app.dependency_overrides[get_db]()
    return web_client(db, phone).get("/api/sms/inbox", params={"after_id": after_id})


def person(db, gender):
    user = add_user(db, gender=gender)
    user.registration_stage = RegistrationStage.COMPLETE
    db.flush()
    return user


def local(user):
    return "0" + user.phone[3:]




def test_a_negative_after_id_is_rejected(client):
    assert inbox(client, ME, after_id=-1).status_code == 422


def test_a_new_number_has_an_empty_inbox(client):
    response = inbox(client, ME)
    assert response.status_code == 200
    assert response.json() == {"messages": []}


def test_the_inbox_holds_both_sides_of_the_conversation_in_order(client):
    post(client, ME, "PENZI")
    messages = inbox(client, ME).json()["messages"]
    assert [m["direction"] for m in messages] == ["IN", "OUT"]
    assert messages[0]["text"] == "PENZI"
    assert messages[1]["text"] == templates.welcome(settings.shortcode)
    assert messages[0]["id"] < messages[1]["id"]


def test_after_id_returns_only_newer_messages(client):
    post(client, ME, "PENZI")
    last_id = inbox(client, ME).json()["messages"][-1]["id"]
    post(client, ME, "PENZI")
    newer = inbox(client, ME, after_id=last_id).json()["messages"]
    assert [m["direction"] for m in newer] == ["IN", "OUT"]
    assert all(m["id"] > last_id for m in newer)


def test_the_target_of_a_lookup_receives_the_notice_in_their_inbox(client, db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    post(client, jamal.phone, local(maria))
    messages = inbox(client, maria.phone).json()["messages"]
    assert [m["direction"] for m in messages] == ["OUT"]
    assert messages[0]["text"] == templates.interest_notice(
        first_name(maria), first_name(jamal), jamal.age, jamal.county, jamal.gender,
        settings.shortcode,
    )


def test_one_persons_activity_does_not_appear_in_a_strangers_inbox(client, db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    post(client, jamal.phone, local(maria))
    assert inbox(client, ME).json() == {"messages": []}
