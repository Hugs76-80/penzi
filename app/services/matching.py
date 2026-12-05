import re
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from app.models.match_session import MatchSession
from app.models.user import RegistrationStage, User
from app.repositories import match_session_repo, user_repo
from app.services import profile_rules as rules
from app.services import registration

PAGE_SIZE = 3
PLACE_MAX = 50
_AGE_RANGE = re.compile(r"([0-9]{1,3})-([0-9]{1,3})")
_OPPOSITE = {"Male": "Female", "Female": "Male"}


class MatchError(StrEnum):
    NOT_REGISTERED = "not_registered"
    NOT_READY = "not_ready"
    BAD_FORMAT = "bad_format"
    AGE_OUT_OF_RANGE = "age_out_of_range"
    NO_SEARCH_YET = "no_search_yet"


@dataclass(frozen=True)
class MatchOutcome:
    error: MatchError | None = None
    total: int = 0
    people: tuple[User, ...] = ()
    remaining: int = 0
    found_gender: str = ""


def _check_searcher(user: User | None) -> MatchError | None:
    if user is None:
        return MatchError.NOT_REGISTERED
    if user.registration_stage == RegistrationStage.STARTED:
        return MatchError.NOT_READY
    return None


def _valid_place(place: str) -> bool:
    return 0 < len(place) <= PLACE_MAX and rules.has_only_name_characters(place, True)


def _page(db: Session, user: User, entry: MatchSession) -> MatchOutcome:
    wanted = _OPPOSITE[user.gender]
    criteria = {
        "wanted_gender": wanted,
        "min_age": entry.min_age,
        "max_age": entry.max_age,
        "place": entry.place,
        "exclude_id": user.id,
    }
    total = user_repo.count_matches(db, **criteria)
    people = user_repo.find_matches(
        db, **criteria, offset=entry.sent_count, limit=PAGE_SIZE
    )
    match_session_repo.record_sent(db, entry, len(people))
    return MatchOutcome(
        total=total,
        people=tuple(people),
        remaining=max(total - entry.sent_count, 0),
        found_gender=wanted,
    )


def search(db: Session, phone: str, fields: list[str]) -> MatchOutcome:
    user = user_repo.get_by_phone(db, phone)
    problem = _check_searcher(user)
    if problem:
        return MatchOutcome(problem)

    if len(fields) != 2:
        return MatchOutcome(MatchError.BAD_FORMAT)
    age_text, place = (rules.clean_text(f) for f in fields)
    found = _AGE_RANGE.fullmatch(age_text)
    if not found or not _valid_place(place):
        return MatchOutcome(MatchError.BAD_FORMAT)

    min_age, max_age = int(found.group(1)), int(found.group(2))
    if not registration.MIN_AGE <= min_age <= max_age <= registration.MAX_AGE:
        return MatchOutcome(MatchError.AGE_OUT_OF_RANGE)

    entry = match_session_repo.save_search(db, user.id, min_age, max_age, place)
    return _page(db, user, entry)


def next_page(db: Session, phone: str) -> MatchOutcome:
    user = user_repo.get_by_phone(db, phone)
    problem = _check_searcher(user)
    if problem:
        return MatchOutcome(problem)

    entry = match_session_repo.get_for_user(db, user.id)
    if entry is None:
        return MatchOutcome(MatchError.NO_SEARCH_YET)
    return _page(db, user, entry)