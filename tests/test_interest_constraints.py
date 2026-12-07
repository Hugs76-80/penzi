import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.interest import Interest
from tests.helpers import add_user


def make_interest(requester, target, **overrides):
    values = {"requester_id": requester.id, "target_id": target.id}
    values.update(overrides)
    return Interest(**values)


def two_users(db):
    return add_user(db, gender="Male"), add_user(db, gender="Female")


def test_a_valid_interest_starts_pending(db):
    jamal, maria = two_users(db)
    interest = make_interest(jamal, maria)
    db.add(interest)
    db.flush()
    assert interest.status == "PENDING"


def test_both_directions_are_allowed(db):
    jamal, maria = two_users(db)
    db.add(make_interest(jamal, maria))
    db.add(make_interest(maria, jamal))
    db.flush()


def test_a_pair_can_only_be_recorded_once(db):
    jamal, maria = two_users(db)
    db.add(make_interest(jamal, maria))
    db.flush()
    db.add(make_interest(jamal, maria))
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize(
    "overrides",
    [
        {"status": "DONE"},
        {"status": ""},
        {"target_id": 999999},
        {"requester_id": 999999},
    ],
)
def test_the_database_rejects_bad_values(db, overrides):
    jamal, maria = two_users(db)
    db.add(make_interest(jamal, maria, **overrides))
    with pytest.raises(IntegrityError):
        db.flush()


def test_nobody_can_be_interested_in_themselves(db):
    jamal, _ = two_users(db)
    db.add(make_interest(jamal, jamal))
    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_a_user_removes_their_interests(db):
    jamal, maria = two_users(db)
    db.add(make_interest(jamal, maria))
    db.flush()
    db.delete(jamal)
    db.flush()
    assert db.scalar(select(func.count()).select_from(Interest)) == 0