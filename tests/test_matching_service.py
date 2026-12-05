import itertools

import pytest

from app.models.match_session import MatchSession
from app.models.user import RegistrationStage
from app.repositories import match_session_repo, user_repo
from app.services import matching
from app.services.matching import MatchError

_numbers = itertools.count(1)
ME = "254711111111"
FIELDS = ["26-30", "Nairobi"]

BAD_SEARCHES = [
    [],
    ["26-30"],
    ["26-30", "Nairobi", "extra"],
    ["26", "Nairobi"],
    ["26-", "Nairobi"],
    ["a-b", "Nairobi"],
    ["26-30", ""],
    ["26-30", "N@irobi"],
    ["26-30", "x" * 51],
    ["-26-30", "Nairobi"],
    ["\u0662\u0666-\u0663\u0660", "Nairobi"],
]


def add_user(
    db,
    *,
    phone=None,
    gender="Female",
    age=28,
    county="Nairobi",
    town="Kasarani",
    stage=RegistrationStage.DETAILS_DONE,
):
    phone = phone or f"2547{next(_numbers):08d}"
    user = user_repo.create(db, phone, "Maria Mwende", age, gender, county, town)
    user.registration_stage = stage.value
    db.flush()
    return user


def add_searcher(db, **overrides):
    values = {
        "phone": ME,
        "gender": "Male",
        "age": 29,
        "county": "Mombasa",
        "town": "Bamburi",
        **overrides,
    }
    return add_user(db, **values)


def add_women(db, count):
    return [add_user(db, age=26 + i % 5) for i in range(count)]


def test_an_unregistered_sender_is_told_to_register(db):
    assert matching.search(db, ME, FIELDS).error == MatchError.NOT_REGISTERED
    assert matching.next_page(db, ME).error == MatchError.NOT_REGISTERED


def test_a_user_who_has_not_finished_details_is_not_ready(db):
    add_searcher(db, stage=RegistrationStage.STARTED)
    assert matching.search(db, ME, FIELDS).error == MatchError.NOT_READY
    assert matching.next_page(db, ME).error == MatchError.NOT_READY


@pytest.mark.parametrize(
    "stage", [RegistrationStage.DETAILS_DONE, RegistrationStage.COMPLETE]
)
def test_finished_users_can_search(db, stage):
    add_searcher(db, stage=stage)
    assert matching.search(db, ME, FIELDS).error is None


@pytest.mark.parametrize("fields", BAD_SEARCHES)
def test_unreadable_searches_are_refused_and_not_saved(db, fields):
    me = add_searcher(db)
    assert matching.search(db, ME, fields).error == MatchError.BAD_FORMAT
    assert match_session_repo.get_for_user(db, me.id) is None


@pytest.mark.parametrize("age_text", ["17-30", "26-100", "30-26", "0-0", "100-120"])
def test_ages_outside_the_rules_are_refused_and_not_saved(db, age_text):
    me = add_searcher(db)
    outcome = matching.search(db, ME, [age_text, "Nairobi"])
    assert outcome.error == MatchError.AGE_OUT_OF_RANGE
    assert match_session_repo.get_for_user(db, me.id) is None


@pytest.mark.parametrize("age_text", ["18-18", "18-99"])
def test_boundary_ages_are_accepted(db, age_text):
    add_searcher(db)
    assert matching.search(db, ME, [age_text, "Nairobi"]).error is None


def test_first_search_returns_the_count_and_a_page_of_three(db):
    me = add_searcher(db)
    add_women(db, 5)
    outcome = matching.search(db, ME, FIELDS)
    assert matching.PAGE_SIZE == 3
    assert outcome.error is None
    assert outcome.total == 5
    assert len(outcome.people) == 3
    assert outcome.remaining == 2
    assert outcome.found_gender == "Female"
    assert match_session_repo.get_for_user(db, me.id).sent_count == 3


def test_next_walks_through_everyone_once_and_then_runs_out(db):
    add_searcher(db)
    women = add_women(db, 5)
    first = matching.search(db, ME, FIELDS)
    second = matching.next_page(db, ME)
    third = matching.next_page(db, ME)
    seen = [*first.people, *second.people]
    assert [len(first.people), len(second.people)] == [3, 2]
    assert len(seen) == 5
    assert {u.id for u in seen} == {u.id for u in women}
    assert (second.remaining, third.people, third.total) == (0, (), 5)


def test_a_new_search_starts_again_from_the_top(db):
    add_searcher(db)
    add_women(db, 5)
    first = matching.search(db, ME, FIELDS)
    matching.next_page(db, ME)
    again = matching.search(db, ME, FIELDS)
    assert [u.id for u in again.people] == [u.id for u in first.people]


def test_a_search_with_no_results_is_still_saved(db):
    me = add_searcher(db)
    outcome = matching.search(db, ME, ["26-30", "Kisumu"])
    assert (outcome.error, outcome.total, outcome.people) == (None, 0, ())
    assert match_session_repo.get_for_user(db, me.id).place == "Kisumu"


def test_an_empty_search_replaces_the_previous_one(db):
    add_searcher(db)
    add_women(db, 5)
    matching.search(db, ME, FIELDS)
    matching.search(db, ME, ["26-30", "Kisumu"])
    outcome = matching.next_page(db, ME)
    assert (outcome.total, outcome.people) == (0, ())


def test_next_before_any_search(db):
    add_searcher(db)
    assert matching.next_page(db, ME).error == MatchError.NO_SEARCH_YET


def test_women_are_shown_men(db):
    add_searcher(db, gender="Female")
    man = add_user(db, gender="Male")
    outcome = matching.search(db, ME, FIELDS)
    assert outcome.found_gender == "Male"
    assert [u.id for u in outcome.people] == [man.id]


def test_place_can_be_the_town_and_extra_spaces_are_ignored(db):
    add_searcher(db)
    woman = add_user(db)
    outcome = matching.search(db, ME, ["26-30", "  kasarani "])
    assert [u.id for u in outcome.people] == [woman.id]


def test_place_limit_matches_the_database_column():
    assert matching.PLACE_MAX == MatchSession.__table__.c.place.type.length