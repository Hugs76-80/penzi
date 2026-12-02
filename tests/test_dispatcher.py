import pytest

from app.config import settings
from app.core import templates
from app.core.dispatcher import dispatch
from app.models.user import RegistrationStage
from app.repositories import user_repo

PHONE = "254712345678"


def test_full_registration_journey(db):
    steps = [
        ("start#Jamal Jalang'o#29#Male#Mombasa#Bamburi", RegistrationStage.STARTED),
        ("details#graduate#accountant#divorced#muslim#somali", RegistrationStage.DETAILS_DONE),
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


@pytest.mark.parametrize("text", ["match#26-30#Nairobi", "NEXT", "YES", "0702556677", "DESCRIBE 0702556677"])
def test_unbuilt_commands_get_the_placeholder(db, text):
    replies = dispatch(db, PHONE, text)
    assert [r.text for r in replies] == [templates.not_available_yet()]