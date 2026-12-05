import pytest

from app.config import settings
from app.core import templates
from app.core.dispatcher import dispatch
from app.models.user import RegistrationStage
from app.repositories import message_log_repo, user_repo
from tests.helpers import ME, add_searcher, add_women

PHONE = "254712345678"


def test_full_registration_journey(db):
    steps = [
        (
            "start#Jamal Jalang'o#29#Male#Mombasa#Bamburi",
            RegistrationStage.STARTED,
        ),
        (
            "details#graduate#accountant#divorced#muslim#somali",
            RegistrationStage.DETAILS_DONE,
        ),
        ("MYSELF tall, dark and handsome", RegistrationStage.COMPLETE),
    ]
    for text, stage in steps:
        replies = dispatch(db, PHONE, text)
        assert len(replies) == 1
        assert replies[0].to == PHONE
        assert user_repo.get_by_phone(db, PHONE).registration_stage == stage


def test_unknown_text_gets_the_help_message(db):
    replies = dispatch(db, PHONE, "hello there")
    assert [r.text for r in replies] == [templates.unknown_command(settings.shortcode)]


@pytest.mark.parametrize("text", ["YES", "0702556677", "DESCRIBE 0702556677"])
def test_unbuilt_commands_get_the_placeholder(db, text):
    replies = dispatch(db, PHONE, text)
    assert [r.text for r in replies] == [templates.not_available_yet()]


def test_match_and_next_are_routed_to_their_handlers(db):
    add_searcher(db)
    add_women(db, 5)
    first = dispatch(db, ME, "match#26-30#Nairobi")
    second = dispatch(db, ME, "NEXT")
    assert [len(first), len(second)] == [2, 1]


def test_a_two_reply_search_is_logged_as_one_in_and_two_out(db):
    add_searcher(db)
    add_women(db, 5)
    dispatch(db, ME, "match#26-30#Nairobi")
    rows = message_log_repo.list_for_phone(db, ME)
    assert [r.direction for r in rows] == ["IN", "OUT", "OUT"]


def test_dispatch_logs_the_message_and_its_reply(db):
    replies = dispatch(db, PHONE, "hello there")
    rows = message_log_repo.list_for_phone(db, PHONE)
    assert [(r.direction, r.text) for r in rows] == [
        ("IN", "hello there"),
        ("OUT", replies[0].text),
    ]


def test_journey_logs_every_exchange_in_order(db):
    messages = [
        "start#Jamal Jalang'o#29#Male#Mombasa#Bamburi",
        "details#graduate#accountant#divorced#muslim#somali",
        "MYSELF tall, dark and handsome",
    ]
    for text in messages:
        dispatch(db, PHONE, text)
    rows = message_log_repo.list_for_phone(db, PHONE)
    assert [r.direction for r in rows] == ["IN", "OUT"] * 3
    assert [r.text for r in rows if r.direction == "IN"] == messages
