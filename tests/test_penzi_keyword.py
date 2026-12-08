import pytest

from app.config import settings
from app.core import templates
from app.core.dispatcher import dispatch
from app.core.parser import Command, parse
from app.handlers import welcome
from app.schemas.sms import Reply
from tests.helpers import ME, add_user

CODE = settings.shortcode


@pytest.mark.parametrize("text", ["PENZI", "penzi", "  Penzi  "])
def test_penzi_is_a_keyword_in_any_case(text):
    parsed = parse(text)
    assert parsed.command == Command.PENZI
    assert parsed.args == []


def test_penzi_with_extra_words_is_not_the_keyword():
    assert parse("penzi please").command == Command.UNKNOWN


def test_the_handler_replies_with_the_welcome_message(db):
    replies = welcome.handle(db, ME, [])
    assert replies == [Reply(to=ME, text=templates.welcome(CODE))]


def test_a_new_number_gets_the_welcome_through_the_dispatcher(db):
    replies = dispatch(db, ME, "PENZI")
    assert [r.text for r in replies] == [templates.welcome(CODE)]


def test_a_registered_user_gets_the_welcome_too(db):
    user = add_user(db, gender="Male")
    replies = dispatch(db, user.phone, "penzi")
    assert [r.text for r in replies] == [templates.welcome(CODE)]
