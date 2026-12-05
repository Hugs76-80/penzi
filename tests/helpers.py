import itertools

from app.models.user import RegistrationStage
from app.repositories import user_repo

_numbers = itertools.count(1)
ME = "254711111111"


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
