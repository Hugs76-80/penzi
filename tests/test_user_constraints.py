import pytest
from sqlalchemy.exc import IntegrityError

from app.models.user import User


def make_user(**overrides):
    values = {
        "phone": "254712345678",
        "name": "Jamal Jalang'o",
        "age": 29,
        "gender": "Male",
        "county": "Mombasa",
        "town": "Bamburi",
    }
    values.update(overrides)
    return User(**values)


def test_a_valid_user_is_accepted(db):
    db.add(make_user())
    db.flush()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("age", 18),
        ("age", 99),
        ("description", "x" * 160),
        ("description", None),
    ],
)
def test_boundary_values_are_accepted(db, field, value):
    db.add(make_user(**{field: value}))
    db.flush()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("age", 17),
        ("age", 100),
        ("age", None),
        ("gender", "Other"),
        ("gender", "male"),
        ("gender", None),
        ("name", None),
        ("county", None),
        ("town", None),
        ("description", "x" * 161),
        ("registration_stage", "DONE"),
    ],
)
def test_the_database_rejects_bad_values(db, field, value):
    db.add(make_user(**{field: value}))
    with pytest.raises(IntegrityError):
        db.flush()