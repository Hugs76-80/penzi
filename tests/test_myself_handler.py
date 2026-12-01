from app.config import settings
from app.core import templates
from app.core.parser import parse
from app.handlers import details, myself, start
from app.repositories import user_repo
from app.schemas.sms import Reply
from app.services.registration import DESCRIPTION_MAX

PHONE = "254712345678"
CODE = settings.shortcode


def register(db):
    return user_repo.create(
        db,
        phone=PHONE,
        name="Jamal Jalang'o",
        age=29,
        gender="Male",
        county="Mombasa",
        town="Bamburi",
    )


def test_a_valid_description_completes_registration(db):
    register(db)
    replies = myself.handle(db, PHONE, ["tall, dark and handsome"])
    assert replies == [Reply(to=PHONE, text=templates.registration_complete(CODE))]
    assert replies[0].text.startswith("You are now registered for dating.")
    user = user_repo.get_by_phone(db, PHONE)
    assert user.description == "Tall, dark and handsome"
    assert user.registration_stage == "COMPLETE"


def test_a_raw_message_through_the_parser_saves_correctly(db):
    register(db)
    parsed = parse("MYSELF   tall, dark and handsome ")
    replies = myself.handle(db, PHONE, parsed.args)
    assert replies[0].text == templates.registration_complete(CODE)
    assert user_repo.get_by_phone(db, PHONE).description == "Tall, dark and handsome"


def test_a_bare_myself_shows_the_format(db):
    register(db)
    parsed = parse("MYSELF")
    replies = myself.handle(db, PHONE, parsed.args)
    assert replies[0].text == templates.description_format_error()
    assert user_repo.get_by_phone(db, PHONE).description is None


def test_an_unregistered_sender_gets_the_welcome_message(db):
    replies = myself.handle(db, PHONE, ["tall"])
    assert replies == [Reply(to=PHONE, text=templates.welcome(CODE))]
    assert user_repo.get_by_phone(db, PHONE) is None


def test_a_description_that_is_too_long_is_refused(db):
    register(db)
    replies = myself.handle(db, PHONE, ["a" * (DESCRIPTION_MAX + 1)])
    assert replies[0].text == templates.description_too_long(DESCRIPTION_MAX)


def test_markup_in_a_description_is_refused(db):
    register(db)
    replies = myself.handle(db, PHONE, ["<b>hi</b>"])
    assert replies[0].text == templates.description_invalid_characters()


def test_a_refused_message_saves_nothing(db):
    register(db)
    myself.handle(db, PHONE, ["<b>hi</b>"])
    user = user_repo.get_by_phone(db, PHONE)
    assert user.description is None
    assert user.registration_stage == "STARTED"


def test_a_completed_user_can_change_their_description(db):
    register(db)
    myself.handle(db, PHONE, ["tall"])
    replies = myself.handle(db, PHONE, ["short and kind"])
    assert replies[0].text == templates.description_updated(CODE)
    assert user_repo.get_by_phone(db, PHONE).description == "Short and kind"


def test_the_whole_registration_through_the_three_handlers(db):
    start.handle(db, PHONE, ["jamal jalang'o", "29", "male", "mombasa", "bamburi"])
    details.handle(db, PHONE, ["graduate", "accountant", "divorced", "muslim", "somali"])
    replies = myself.handle(db, PHONE, ["tall, dark and handsome"])
    assert replies[0].text == templates.registration_complete(CODE)
    user = user_repo.get_by_phone(db, PHONE)
    assert user.name == "Jamal Jalang'o"
    assert user.education == "Graduate"
    assert user.description == "Tall, dark and handsome"
    assert user.registration_stage == "COMPLETE"