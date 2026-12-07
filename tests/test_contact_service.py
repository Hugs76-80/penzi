from app.models.user import RegistrationStage
from app.repositories import interest_repo
from app.services import contact
from app.services.contact import ContactError
from tests.helpers import add_user

STRANGER = "254700000000"


def person(db, gender, stage=RegistrationStage.COMPLETE, description=None):
    user = add_user(db, gender=gender)
    user.registration_stage = stage
    user.description = description
    db.flush()
    return user


# ---------- lookup ----------


def test_lookup_by_unregistered_sender(db):
    maria = person(db, "Female")
    assert contact.lookup(db, STRANGER, maria.phone).error == ContactError.NOT_REGISTERED


def test_lookup_by_sender_who_has_not_finished_details(db):
    jamal = person(db, "Male", stage=RegistrationStage.STARTED)
    maria = person(db, "Female")
    assert contact.lookup(db, jamal.phone, maria.phone).error == ContactError.NOT_READY


def test_lookup_of_unreadable_number(db):
    jamal = person(db, "Male")
    assert contact.lookup(db, jamal.phone, "abc").error == ContactError.NOT_FOUND


def test_lookup_of_unknown_number(db):
    jamal = person(db, "Male")
    assert contact.lookup(db, jamal.phone, STRANGER).error == ContactError.NOT_FOUND


def test_lookup_of_person_who_has_not_finished_details(db):
    jamal = person(db, "Male")
    maria = person(db, "Female", stage=RegistrationStage.STARTED)
    assert contact.lookup(db, jamal.phone, maria.phone).error == ContactError.NOT_FOUND


def test_lookup_of_own_number(db):
    jamal = person(db, "Male")
    assert contact.lookup(db, jamal.phone, jamal.phone).error == ContactError.OWN_NUMBER


def test_first_lookup_records_interest_and_notifies(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    out = contact.lookup(db, jamal.phone, maria.phone)
    assert out.error is None
    assert out.other == maria
    assert out.notify is True
    assert interest_repo.get(db, jamal.id, maria.id) is not None


def test_repeat_lookup_does_not_notify_again(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    first = contact.lookup(db, jamal.phone, maria.phone)
    stored = interest_repo.get(db, jamal.id, maria.id)
    again = contact.lookup(db, jamal.phone, maria.phone)
    assert first.notify is True
    assert again.error is None
    assert again.notify is False
    assert interest_repo.get(db, jamal.id, maria.id) == stored


# ---------- describe ----------


def test_describe_by_unregistered_sender(db):
    maria = person(db, "Female")
    assert contact.describe(db, STRANGER, maria.phone).error == ContactError.NOT_REGISTERED


def test_describe_with_unreadable_number(db):
    jamal = person(db, "Male")
    assert contact.describe(db, jamal.phone, "abc").error == ContactError.BAD_FORMAT


def test_describe_of_stranger_is_not_allowed(db):
    jamal = person(db, "Male")
    maria = person(db, "Female", description="Loves hiking")
    assert contact.describe(db, jamal.phone, maria.phone).error == ContactError.NOT_ALLOWED


def test_describe_of_unknown_number_looks_the_same_as_a_stranger(db):
    jamal = person(db, "Male")
    assert contact.describe(db, jamal.phone, STRANGER).error == ContactError.NOT_ALLOWED


def test_describe_works_after_a_lookup(db):
    jamal = person(db, "Male")
    maria = person(db, "Female", description="Loves hiking")
    contact.lookup(db, jamal.phone, maria.phone)
    out = contact.describe(db, jamal.phone, maria.phone)
    assert out.error is None
    assert out.other == maria


def test_describe_when_the_person_wrote_nothing(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    contact.lookup(db, jamal.phone, maria.phone)
    out = contact.describe(db, jamal.phone, maria.phone)
    assert out.error == ContactError.NO_DESCRIPTION
    assert out.other == maria


# ---------- YES ----------


def test_yes_by_unregistered_sender(db):
    assert contact.accept(db, STRANGER).error == ContactError.NOT_REGISTERED


def test_yes_with_nothing_waiting(db):
    maria = person(db, "Female")
    assert contact.accept(db, maria.phone).error == ContactError.NO_REQUESTS


def test_yes_accepts_only_the_most_recent_request(db):
    jamal = person(db, "Male")
    linet = person(db, "Male")
    maria = person(db, "Female")
    contact.lookup(db, jamal.phone, maria.phone)
    contact.lookup(db, linet.phone, maria.phone)
    out = contact.accept(db, maria.phone)
    assert out.error is None
    assert out.other == linet
    assert interest_repo.get(db, linet.id, maria.id).status == "ACCEPTED"
    assert interest_repo.get(db, jamal.id, maria.id).status == "PENDING"


def test_a_second_yes_accepts_the_next_request(db):
    jamal = person(db, "Male")
    linet = person(db, "Male")
    maria = person(db, "Female")
    contact.lookup(db, jamal.phone, maria.phone)
    contact.lookup(db, linet.phone, maria.phone)
    contact.accept(db, maria.phone)
    assert contact.accept(db, maria.phone).other == jamal
    assert contact.accept(db, maria.phone).error == ContactError.NO_REQUESTS


def test_after_yes_the_accepter_may_describe_the_requester(db):
    jamal = person(db, "Male", description="Plays football")
    maria = person(db, "Female")
    contact.lookup(db, jamal.phone, maria.phone)
    assert contact.describe(db, maria.phone, jamal.phone).error == ContactError.NOT_ALLOWED
    contact.accept(db, maria.phone)
    out = contact.describe(db, maria.phone, jamal.phone)
    assert out.error is None
    assert out.other == jamal
