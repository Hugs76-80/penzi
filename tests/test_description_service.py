import pytest
from sqlalchemy import func, select

from app.models.user import User
from app.repositories import user_repo
from app.services import registration
from app.services.registration import DescriptionError

PHONE = "254712345678"
DETAILS = {
    "education": "Graduate",
    "profession": "Accountant",
    "marital_status": "divorced",
    "religion": "Muslim",
    "ethnicity": "Somali",
}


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


def count_users(db):
    return db.scalar(select(func.count()).select_from(User))


def test_a_valid_description_is_saved_and_completes_registration(db):
    register(db)
    outcome = registration.save_user_description(db, PHONE, "tall, dark and handsome")
    assert outcome.error is None
    assert outcome.user.description == "Tall, dark and handsome"
    assert outcome.user.registration_stage == "COMPLETE"
    assert outcome.was_complete is False


def test_extra_spaces_and_line_breaks_are_collapsed(db):
    register(db)
    outcome = registration.save_user_description(
        db, PHONE, "  tall,   dark \n and handsome "
    )
    assert outcome.user.description == "Tall, dark and handsome"


def test_only_the_first_letter_is_changed(db):
    register(db)
    outcome = registration.save_user_description(db, PHONE, "i love ICT and #music")
    assert outcome.user.description == "I love ICT and #music"


def test_a_description_after_details_completes_and_keeps_the_details(db):
    user = register(db)
    user_repo.save_details(db, user, **DETAILS)
    outcome = registration.save_user_description(db, PHONE, "tall and kind")
    assert outcome.user.registration_stage == "COMPLETE"
    assert outcome.user.education == "Graduate"


def test_a_description_without_details_still_completes_registration(db):
    register(db)
    outcome = registration.save_user_description(db, PHONE, "chocolate, lovely")
    assert outcome.user.registration_stage == "COMPLETE"
    assert outcome.user.education is None


def test_a_second_description_overwrites_the_first(db):
    register(db)
    registration.save_user_description(db, PHONE, "tall")
    outcome = registration.save_user_description(db, PHONE, "short and kind")
    assert outcome.user.description == "Short and kind"
    assert outcome.was_complete is True


def test_an_unregistered_sender_is_told_to_register(db):
    outcome = registration.save_user_description(db, PHONE, "tall")
    assert outcome.error == DescriptionError.NOT_REGISTERED
    assert outcome.user is None
    assert count_users(db) == 0


@pytest.mark.parametrize("text", ["", "   ", "\n"])
def test_an_empty_description_is_refused(db, text):
    register(db)
    outcome = registration.save_user_description(db, PHONE, text)
    assert outcome.error == DescriptionError.EMPTY


def test_a_description_over_the_limit_is_refused(db):
    register(db)
    outcome = registration.save_user_description(db, PHONE, "a" * 161)
    assert outcome.error == DescriptionError.TOO_LONG


def test_a_description_exactly_at_the_limit_is_allowed(db):
    register(db)
    outcome = registration.save_user_description(db, PHONE, "a" * 160)
    assert outcome.error is None


@pytest.mark.parametrize("text", ["<b>hi</b>", "hello > world", "bad\x00text"])
def test_markup_and_control_characters_are_refused(db, text):
    register(db)
    outcome = registration.save_user_description(db, PHONE, text)
    assert outcome.error == DescriptionError.INVALID_CHARACTERS


def test_a_refused_description_changes_nothing(db):
    register(db)
    registration.save_user_description(db, PHONE, "<b>hi</b>")
    user = user_repo.get_by_phone(db, PHONE)
    assert user.description is None
    assert user.registration_stage == "STARTED"


def test_phone_must_be_in_stored_format():
    with pytest.raises(ValueError):
        registration.save_user_description(None, "0712345678", "tall")