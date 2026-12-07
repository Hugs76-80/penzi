from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from app.models.user import RegistrationStage, User
from app.repositories import interest_repo, user_repo
from app.utils.phone import normalize_phone

READY_STAGES = {RegistrationStage.DETAILS_DONE.value, RegistrationStage.COMPLETE.value}


class ContactError(StrEnum):
    NOT_REGISTERED = "NOT_REGISTERED"  # sender never sent start#
    NOT_READY = "NOT_READY"  # sender has not finished details#
    BAD_FORMAT = "BAD_FORMAT"  # DESCRIBE without a readable number
    NOT_FOUND = "NOT_FOUND"  # lookup: no such (finished) user
    OWN_NUMBER = "OWN_NUMBER"  # lookup of yourself
    NOT_ALLOWED = "NOT_ALLOWED"  # DESCRIBE for someone whose details you lack
    NO_DESCRIPTION = "NO_DESCRIPTION"  # that person wrote none
    NO_REQUESTS = "NO_REQUESTS"  # YES with nothing waiting


@dataclass(frozen=True)
class ContactOutcome:
    error: ContactError | None = None
    me: User | None = None  # the sender
    other: User | None = None  # the person looked up / described / accepted
    notify: bool = False  # lookup only: send the target a notice


def _is_ready(user: User) -> bool:
    return str(user.registration_stage) in READY_STAGES


def _sender(db: Session, phone: str) -> tuple[User | None, ContactError | None]:
    me = user_repo.get_by_phone(db, phone)
    if me is None:
        return None, ContactError.NOT_REGISTERED
    if not _is_ready(me):
        return None, ContactError.NOT_READY
    return me, None


def _find_by_typed_number(db: Session, number_text: str) -> User | None:
    number = normalize_phone(number_text)
    return user_repo.get_by_phone(db, number) if number else None


def lookup(db: Session, phone: str, number_text: str) -> ContactOutcome:
    """Sender asks for the details of the person who owns number_text."""
    me, error = _sender(db, phone)
    if me is None:
        return ContactOutcome(error=error)

    target = _find_by_typed_number(db, number_text)
    if target is not None and target.id == me.id:
        return ContactOutcome(error=ContactError.OWN_NUMBER)
    if target is None or not _is_ready(target):
        return ContactOutcome(error=ContactError.NOT_FOUND)

    # First time only: record the interest and tell the target.
    notify = interest_repo.get(db, me.id, target.id) is None
    if notify:
        interest_repo.create(db, me.id, target.id)
    return ContactOutcome(me=me, other=target, notify=notify)


def describe(db: Session, phone: str, number_text: str) -> ContactOutcome:
    """Sender asks for the self-description of someone whose details they hold."""
    me, error = _sender(db, phone)
    if me is None:
        return ContactOutcome(error=error)
    if normalize_phone(number_text) is None:
        return ContactOutcome(error=ContactError.BAD_FORMAT)

    other = _find_by_typed_number(db, number_text)
    # Unknown people and people you hold no details of get the same answer,
    # so DESCRIBE cannot be used to probe who is registered.
    if other is None or not interest_repo.has_details_of(db, me.id, other.id):
        return ContactOutcome(error=ContactError.NOT_ALLOWED)
    if not other.description:
        return ContactOutcome(error=ContactError.NO_DESCRIPTION, me=me, other=other)
    return ContactOutcome(me=me, other=other)


def accept(db: Session, phone: str) -> ContactOutcome:
    """YES: accept the most recent pending request and receive its sender's details."""
    me, error = _sender(db, phone)
    if me is None:
        return ContactOutcome(error=error)

    pending = interest_repo.latest_pending_for(db, me.id)
    if pending is None:
        return ContactOutcome(error=ContactError.NO_REQUESTS)

    requester = user_repo.get_by_id(db, pending.requester_id)
    interest_repo.mark_accepted(db, pending)
    return ContactOutcome(me=me, other=requester)
