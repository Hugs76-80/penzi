import pytest
from sqlalchemy import func, select

from app.models.user import User
from app.repositories import user_repo
from app.services import registration
from app.services.registration import DetailsError

PHONE = "254712345678"
FIELDS = ["diploma", "driver", "single", "christian", "mijikenda"]


def register(db, phone=PHONE):
    return user_repo.create(
        db,
        phone=phone,
        name="Jamal Jalang'o",
        age=29,
        gender="Male",
        county="Mombasa",
        town="Bamburi",
    )


def fields_with(index, value):
    changed = list(FIELDS)
    changed[index] = value
    return changed


def count_users(db):
    return db.scalar(select(func.count()).select_from(User))


def test_valid_details_are_saved_and_the_stage_advances(db):
    register(db)
    outcome = registration.save_user_details(db, PHONE, FIELDS)
    assert outcome.error is None
    user = outcome.user
    assert user.education == "Diploma"
    assert user.profession == "Driver"
    assert user.marital_status == "single"
    assert user.religion == "Christian"
    assert user.ethnicity == "Mijikenda"
    assert user.registration_stage == "DETAILS_DONE"


def test_the_pdf_example_is_stored_the_way_the_pdf_shows_it(db):
    register(db)
    fields = ["graduate", "accountant", "divorced", "muslim", "somali"]
    user = registration.save_user_details(db, PHONE, fields).user
    assert user.education == "Graduate"
    assert user.profession == "Accountant"
    assert user.marital_status == "divorced"
    assert user.religion == "Muslim"
    assert user.ethnicity == "Somali"


def test_extra_spaces_are_cleaned(db):
    register(db)
    messy = ["  diploma ", " driver ", " single", "christian ", "  mijikenda"]
    user = registration.save_user_details(db, PHONE, messy).user
    assert user.education == "Diploma"
    assert user.profession == "Driver"


def test_every_word_of_a_profession_gets_a_capital(db):
    register(db)
    fields = fields_with(1, "senior  software   engineer")
    user = registration.save_user_details(db, PHONE, fields).user
    assert user.profession == "Senior Software Engineer"


def test_listed_options_are_matched_ignoring_case(db):
    register(db)
    fields = ["DIPLOMA", "driver", "SINGLE", "CHRISTIAN", "MIJIKENDA"]
    user = registration.save_user_details(db, PHONE, fields).user
    assert user.education == "Diploma"
    assert user.marital_status == "single"
    assert user.religion == "Christian"
    assert user.ethnicity == "Mijikenda"


def test_alternative_spellings_are_accepted(db):
    register(db)
    fields = ["degree", "nurse", "widow", "islam", "gusii"]
    user = registration.save_user_details(db, PHONE, fields).user
    assert user.education == "Graduate"
    assert user.profession == "Nurse"
    assert user.marital_status == "widowed"
    assert user.religion == "Muslim"
    assert user.ethnicity == "Kisii"


def test_an_unregistered_sender_is_told_to_register(db):
    outcome = registration.save_user_details(db, PHONE, FIELDS)
    assert outcome.error == DetailsError.NOT_REGISTERED
    assert outcome.user is None
    assert count_users(db) == 0


@pytest.mark.parametrize("bad", [[], FIELDS[:4], FIELDS + ["extra"]])
def test_wrong_number_of_fields_is_refused(db, bad):
    register(db)
    outcome = registration.save_user_details(db, PHONE, bad)
    assert outcome.error == DetailsError.WRONG_FIELD_COUNT


@pytest.mark.parametrize(
    ("index", "value"), [(0, ""), (1, "   "), (2, ""), (3, "   "), (4, "")]
)
def test_an_empty_field_is_refused(db, index, value):
    register(db)
    outcome = registration.save_user_details(db, PHONE, fields_with(index, value))
    assert outcome.error == DetailsError.MISSING_FIELD


def test_a_profession_over_its_column_size_is_refused(db):
    register(db)
    outcome = registration.save_user_details(db, PHONE, fields_with(1, "a" * 51))
    assert outcome.error == DetailsError.FIELD_TOO_LONG


def test_a_profession_exactly_at_its_column_size_is_allowed(db):
    register(db)
    outcome = registration.save_user_details(db, PHONE, fields_with(1, "a" * 50))
    assert outcome.error is None


@pytest.mark.parametrize(
    ("index", "value", "error"),
    [
        (0, "kindergarten", DetailsError.INVALID_EDUCATION),
        (2, "complicated", DetailsError.INVALID_MARITAL_STATUS),
        (3, "pastafarian", DetailsError.INVALID_RELIGION),
        (4, "unknown tribe", DetailsError.INVALID_ETHNICITY),
    ],
)
def test_a_value_that_is_not_on_the_list_is_refused(db, index, value, error):
    register(db)
    outcome = registration.save_user_details(db, PHONE, fields_with(index, value))
    assert outcome.error == error


@pytest.mark.parametrize(
    "profession", ["driver<script>", "driver1", "driver; DROP TABLE users"]
)
def test_a_profession_with_unsafe_characters_is_refused(db, profession):
    register(db)
    outcome = registration.save_user_details(db, PHONE, fields_with(1, profession))
    assert outcome.error == DetailsError.INVALID_CHARACTERS


def test_a_refused_message_changes_nothing(db):
    register(db)
    registration.save_user_details(db, PHONE, fields_with(2, "complicated"))
    user = user_repo.get_by_phone(db, PHONE)
    assert user.education is None
    assert user.registration_stage == "STARTED"


def test_sending_details_again_overwrites_the_old_values(db):
    register(db)
    registration.save_user_details(db, PHONE, FIELDS)
    again = ["graduate", "accountant", "divorced", "muslim", "somali"]
    user = registration.save_user_details(db, PHONE, again).user
    assert user.education == "Graduate"
    assert user.marital_status == "divorced"
    assert user.registration_stage == "DETAILS_DONE"


def test_details_after_completion_keep_the_stage_complete(db):
    user = register(db)
    user_repo.save_description(db, user, "tall, dark and handsome")
    outcome = registration.save_user_details(db, PHONE, FIELDS)
    assert outcome.user.registration_stage == "COMPLETE"
    assert outcome.user.education == "Diploma"


def test_phone_must_be_in_stored_format():
    with pytest.raises(ValueError):
        registration.save_user_details(None, "0712345678", FIELDS)


def test_the_profession_limit_matches_the_database_column():
    assert registration.PROFESSION_MAX == User.__table__.c.profession.type.length