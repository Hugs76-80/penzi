from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import RegistrationStage, User
from app.repositories import user_repo
from app.services import profile_rules as rules

MIN_AGE = 18
MAX_AGE = 99
NAME_MAX = 100
COUNTY_MAX = 50
TOWN_MAX = 50
PROFESSION_MAX = 50
DESCRIPTION_MAX = 160
_GENDERS = {"male": "Male", "female": "Female"}


class StartError(StrEnum):
    WRONG_FIELD_COUNT = "wrong_field_count"
    MISSING_FIELD = "missing_field"
    FIELD_TOO_LONG = "field_too_long"
    INVALID_CHARACTERS = "invalid_characters"
    AGE_NOT_A_NUMBER = "age_not_a_number"
    AGE_OUT_OF_RANGE = "age_out_of_range"
    INVALID_GENDER = "invalid_gender"
    ALREADY_REGISTERED = "already_registered"


@dataclass(frozen=True)
class StartOutcome:
    error: StartError | None = None
    user: User | None = None


def _check_text(
    value: str, max_length: int, allow_digits: bool = False
) -> StartError | None:
    if not value:
        return StartError.MISSING_FIELD
    if len(value) > max_length:
        return StartError.FIELD_TOO_LONG
    if not rules.has_only_name_characters(value, allow_digits):
        return StartError.INVALID_CHARACTERS
    return None


def start_registration(db: Session, phone: str, fields: list[str]) -> StartOutcome:
    existing = user_repo.get_by_phone(db, phone)
    if existing is not None:
        return StartOutcome(StartError.ALREADY_REGISTERED, existing)

    if len(fields) != 5:
        return StartOutcome(StartError.WRONG_FIELD_COUNT)
    name, age_text, gender_text, county, town = (rules.clean_text(f) for f in fields)

    problem = _check_text(name, NAME_MAX)
    if problem:
        return StartOutcome(problem)

    if not (age_text.isascii() and age_text.isdigit()):
        return StartOutcome(StartError.AGE_NOT_A_NUMBER)
    if len(age_text) > 3:
        return StartOutcome(StartError.AGE_OUT_OF_RANGE)
    age = int(age_text)
    if not MIN_AGE <= age <= MAX_AGE:
        return StartOutcome(StartError.AGE_OUT_OF_RANGE)

    gender = _GENDERS.get(gender_text.lower())
    if gender is None:
        return StartOutcome(StartError.INVALID_GENDER)

    problem = _check_text(county, COUNTY_MAX) or _check_text(
        town, TOWN_MAX, allow_digits=True
    )
    if problem:
        return StartOutcome(problem)

    try:
        with db.begin_nested():
            user = user_repo.create(
                db,
                phone=phone,
                name=rules.title_case_words(name),
                age=age,
                gender=gender,
                county=rules.title_case_words(county),
                town=rules.title_case_words(town),
            )
    except IntegrityError:
        winner = user_repo.get_by_phone(db, phone)
        if winner is None:
            raise
        return StartOutcome(StartError.ALREADY_REGISTERED, winner)
    return StartOutcome(user=user)



class DetailsError(StrEnum):
    NOT_REGISTERED = "not_registered"
    WRONG_FIELD_COUNT = "wrong_field_count"
    MISSING_FIELD = "missing_field"
    FIELD_TOO_LONG = "field_too_long"
    INVALID_CHARACTERS = "invalid_characters"
    INVALID_EDUCATION = "invalid_education"
    INVALID_MARITAL_STATUS = "invalid_marital_status"
    INVALID_RELIGION = "invalid_religion"
    INVALID_ETHNICITY = "invalid_ethnicity"


@dataclass(frozen=True)
class DetailsOutcome:
    error: DetailsError | None = None
    user: User | None = None


def save_user_details(db: Session, phone: str, fields: list[str]) -> DetailsOutcome:
    user = user_repo.get_by_phone(db, phone)
    if user is None:
        return DetailsOutcome(DetailsError.NOT_REGISTERED)

    if len(fields) != 5:
        return DetailsOutcome(DetailsError.WRONG_FIELD_COUNT, user)
    cleaned = [rules.clean_text(f) for f in fields]
    if not all(cleaned):
        return DetailsOutcome(DetailsError.MISSING_FIELD, user)

    education = rules.match_option(cleaned[0], rules.EDUCATION, rules.EDUCATION_ALIASES)
    if education is None:
        return DetailsOutcome(DetailsError.INVALID_EDUCATION, user)

    profession = cleaned[1]
    if len(profession) > PROFESSION_MAX:
        return DetailsOutcome(DetailsError.FIELD_TOO_LONG, user)
    if not rules.has_only_name_characters(profession):
        return DetailsOutcome(DetailsError.INVALID_CHARACTERS, user)
    profession = rules.title_case_words(profession)

    marital_status = rules.match_option(
        cleaned[2], rules.MARITAL_STATUS, rules.MARITAL_STATUS_ALIASES
    )
    if marital_status is None:
        return DetailsOutcome(DetailsError.INVALID_MARITAL_STATUS, user)

    religion = rules.match_option(cleaned[3], rules.RELIGION, rules.RELIGION_ALIASES)
    if religion is None:
        return DetailsOutcome(DetailsError.INVALID_RELIGION, user)

    ethnicity = rules.match_option(cleaned[4], rules.ETHNICITY, rules.ETHNICITY_ALIASES)
    if ethnicity is None:
        return DetailsOutcome(DetailsError.INVALID_ETHNICITY, user)

    user_repo.save_details(
        db,
        user,
        education=education,
        profession=profession,
        marital_status=marital_status,
        religion=religion,
        ethnicity=ethnicity,
    )
    return DetailsOutcome(user=user)



class DescriptionError(StrEnum):
    NOT_REGISTERED = "not_registered"
    EMPTY = "empty"
    TOO_LONG = "too_long"
    INVALID_CHARACTERS = "invalid_characters"


@dataclass(frozen=True)
class DescriptionOutcome:
    error: DescriptionError | None = None
    user: User | None = None
    was_complete: bool = False


def save_user_description(db: Session, phone: str, text: str) -> DescriptionOutcome:
    user = user_repo.get_by_phone(db, phone)
    if user is None:
        return DescriptionOutcome(DescriptionError.NOT_REGISTERED)

    cleaned = rules.clean_text(text)
    if not cleaned:
        return DescriptionOutcome(DescriptionError.EMPTY, user)
    if len(cleaned) > DESCRIPTION_MAX:
        return DescriptionOutcome(DescriptionError.TOO_LONG, user)
    if not rules.is_safe_free_text(cleaned):
        return DescriptionOutcome(DescriptionError.INVALID_CHARACTERS, user)

    was_complete = user.registration_stage == RegistrationStage.COMPLETE
    user_repo.save_description(db, user, rules.capitalise_first(cleaned))
    return DescriptionOutcome(user=user, was_complete=was_complete)