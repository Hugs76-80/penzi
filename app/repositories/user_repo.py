from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.user import RegistrationStage, User
from app.utils.phone import normalize_phone

_STAGES = list(RegistrationStage)
_SEARCHABLE_STAGES = (
    RegistrationStage.DETAILS_DONE.value,
    RegistrationStage.COMPLETE.value,
)


def _require_stored_format(phone: str) -> None:
    if normalize_phone(phone) != phone:
        raise ValueError(f"Phone must be in stored format 2547XXXXXXXX, got {phone!r}")


def _advance_stage(user: User, stage: RegistrationStage) -> None:
    current = RegistrationStage(user.registration_stage)
    if _STAGES.index(current) < _STAGES.index(stage):
        user.registration_stage = stage.value


def get_by_phone(db: Session, phone: str) -> User | None:
    _require_stored_format(phone)
    return db.scalar(select(User).where(User.phone == phone))


def create(
    db: Session,
    phone: str,
    name: str,
    age: int,
    gender: str,
    county: str,
    town: str,
) -> User:
    _require_stored_format(phone)
    user = User(
        phone=phone,
        name=name,
        age=age,
        gender=gender,
        county=county,
        town=town,
        registration_stage=RegistrationStage.STARTED.value,
    )
    db.add(user)
    db.flush()
    return user


def save_details(
    db: Session,
    user: User,
    education: str,
    profession: str,
    marital_status: str,
    religion: str,
    ethnicity: str,
) -> User:
    user.education = education
    user.profession = profession
    user.marital_status = marital_status
    user.religion = religion
    user.ethnicity = ethnicity
    _advance_stage(user, RegistrationStage.DETAILS_DONE)
    db.flush()
    return user


def save_description(db: Session, user: User, description: str) -> User:
    user.description = description
    _advance_stage(user, RegistrationStage.COMPLETE)
    db.flush()
    return user


def _match_conditions(
    wanted_gender: str, min_age: int, max_age: int, place: str, exclude_id: int
) -> list:
    key = place.strip().lower()
    return [
        User.gender == wanted_gender,
        User.age.between(min_age, max_age),
        User.registration_stage.in_(_SEARCHABLE_STAGES),
        User.id != exclude_id,
        or_(func.lower(User.county) == key, func.lower(User.town) == key),
    ]


def count_matches(
    db: Session,
    *,
    wanted_gender: str,
    min_age: int,
    max_age: int,
    place: str,
    exclude_id: int,
) -> int:
    conditions = _match_conditions(wanted_gender, min_age, max_age, place, exclude_id)
    return db.scalar(select(func.count()).select_from(User).where(*conditions)) or 0


def find_matches(
    db: Session,
    *,
    wanted_gender: str,
    min_age: int,
    max_age: int,
    place: str,
    exclude_id: int,
    offset: int,
    limit: int,
) -> list[User]:
    conditions = _match_conditions(wanted_gender, min_age, max_age, place, exclude_id)
    query = (
        select(User)
        .where(*conditions)
        .order_by(User.age, User.id)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(query).all())

def get_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)
