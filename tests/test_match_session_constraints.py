import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models.match_session import MatchSession
from app.models.user import User


def make_user(db, phone="254712345678"):
    user = User(
        phone=phone,
        name="Jamal Jalang'o",
        age=29,
        gender="Male",
        county="Mombasa",
        town="Bamburi",
    )
    db.add(user)
    db.flush()
    return user


def make_session(user_id, **overrides):
    values = {"user_id": user_id, "min_age": 26, "max_age": 30, "place": "Nairobi"}
    values.update(overrides)
    return MatchSession(**values)


def test_a_valid_session_is_accepted_and_starts_at_zero(db):
    user = make_user(db)
    session = make_session(user.id)
    db.add(session)
    db.flush()
    assert session.sent_count == 0


@pytest.mark.parametrize(
    ("low", "high"),
    [(18, 18), (99, 99), (18, 99)],
)
def test_boundary_ages_are_accepted(db, low, high):
    user = make_user(db)
    db.add(make_session(user.id, min_age=low, max_age=high))
    db.flush()


@pytest.mark.parametrize(
    "overrides",
    [
        {"min_age": 17},
        {"max_age": 100},
        {"min_age": 30, "max_age": 26},
        {"sent_count": -1},
        {"place": None},
        {"user_id": 999999},
    ],
)
def test_the_database_rejects_bad_values(db, overrides):
    user = make_user(db)
    values = {"user_id": user.id, **overrides}
    db.add(make_session(**values))
    with pytest.raises(IntegrityError):
        db.flush()


def test_one_session_per_user(db):
    user = make_user(db)
    db.add(make_session(user.id))
    db.flush()
    db.add(make_session(user.id, place="Mombasa"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_a_user_removes_their_session(db):
    user = make_user(db)
    db.add(make_session(user.id))
    db.flush()
    db.delete(user)
    db.flush()
    assert db.scalar(select(func.count()).select_from(MatchSession)) == 0