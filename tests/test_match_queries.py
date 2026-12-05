import itertools

import pytest

from app.models.user import RegistrationStage
from app.repositories import user_repo

_numbers = itertools.count(1)

SEARCH = {
    "wanted_gender": "Female",
    "min_age": 26,
    "max_age": 30,
    "place": "Nairobi",
    "exclude_id": 0,
}


def add_user(
    db,
    *,
    gender="Female",
    age=28,
    county="Nairobi",
    town="Kasarani",
    stage=RegistrationStage.DETAILS_DONE,
):
    phone = f"2547{next(_numbers):08d}"
    user = user_repo.create(db, phone, "Maria Mwende", age, gender, county, town)
    user.registration_stage = stage.value
    db.flush()
    return user


def find(db, offset=0, limit=50, **overrides):
    search = {**SEARCH, **overrides}
    return user_repo.find_matches(db, **search, offset=offset, limit=limit)


def count(db, **overrides):
    return user_repo.count_matches(db, **{**SEARCH, **overrides})


@pytest.mark.parametrize(
    "place", ["Nairobi", "nairobi", "NAIROBI", "Kasarani", "kasarani"]
)
def test_place_matches_county_or_town_ignoring_case(db, place):
    maria = add_user(db)
    assert find(db, place=place) == [maria]
    assert count(db, place=place) == 1


@pytest.mark.parametrize(
    "place", ["Nai", "Nairobi West", "%", "_airobi", "Mombasa", ""]
)
def test_place_must_match_exactly(db, place):
    add_user(db)
    assert find(db, place=place) == []
    assert count(db, place=place) == 0


def test_age_range_is_inclusive(db):
    for age in (25, 26, 30, 31):
        add_user(db, age=age)
    assert [u.age for u in find(db)] == [26, 30]


def test_only_the_wanted_gender_is_found(db):
    woman = add_user(db, gender="Female")
    add_user(db, gender="Male")
    assert find(db) == [woman]


def test_people_who_have_not_finished_details_are_hidden(db):
    add_user(db, stage=RegistrationStage.STARTED)
    done = add_user(db, stage=RegistrationStage.DETAILS_DONE)
    complete = add_user(db, stage=RegistrationStage.COMPLETE)
    assert {u.id for u in find(db)} == {done.id, complete.id}


def test_the_searcher_is_excluded(db):
    me = add_user(db)
    other = add_user(db)
    assert find(db, exclude_id=me.id) == [other]


def test_results_are_sorted_by_age_then_registration(db):
    users = [add_user(db, age=age) for age in (30, 26, 28, 28, 27)]
    expected = [users[1], users[4], users[2], users[3], users[0]]
    assert find(db) == expected


def test_paging_walks_the_list_without_repeats_or_gaps(db):
    for i in range(7):
        add_user(db, age=26 + i % 5)
    first = find(db, offset=0, limit=3)
    second = find(db, offset=3, limit=3)
    third = find(db, offset=6, limit=3)
    assert [len(first), len(second), len(third)] == [3, 3, 1]
    assert first + second + third == find(db)
    assert count(db) == 7