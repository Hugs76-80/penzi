from app.config import settings
from app.core import templates
from app.core.dispatcher import dispatch
from app.handlers import describe, lookup, yes
from app.handlers._contact_replies import first_name, profile_of
from app.models.user import RegistrationStage
from tests.helpers import add_user

CODE = settings.shortcode
STRANGER = "254700000000"


def person(db, gender, description=None, stage=RegistrationStage.COMPLETE):
    user = add_user(db, gender=gender)
    user.registration_stage = stage
    user.description = description
    db.flush()
    return user


def local(user):
    """The number as someone would type it: 0712..."""
    return "0" + user.phone[3:]


# ---------- lookup ----------


def test_lookup_replies_with_the_profile_and_notifies_the_target(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    replies = lookup.handle(db, jamal.phone, [maria.phone])
    assert len(replies) == 2
    assert replies[0].to == jamal.phone
    assert replies[0].text == templates.profile_details(profile_of(maria))
    assert replies[1].to == maria.phone
    assert replies[1].text == templates.interest_notice(
        first_name(maria), first_name(jamal), jamal.age, jamal.county, jamal.gender, CODE
    )


def test_a_repeat_lookup_resends_the_profile_without_notifying(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    lookup.handle(db, jamal.phone, [maria.phone])
    replies = lookup.handle(db, jamal.phone, [maria.phone])
    assert len(replies) == 1
    assert replies[0].to == jamal.phone


def test_lookup_of_unknown_number(db):
    jamal = person(db, "Male")
    replies = lookup.handle(db, jamal.phone, [STRANGER])
    assert replies[0].text == templates.lookup_not_found()


def test_lookup_of_own_number(db):
    jamal = person(db, "Male")
    replies = lookup.handle(db, jamal.phone, [jamal.phone])
    assert replies[0].text == templates.lookup_own_number()


def test_lookup_by_unregistered_sender_gets_the_welcome(db):
    maria = person(db, "Female")
    replies = lookup.handle(db, STRANGER, [maria.phone])
    assert replies[0].text == templates.welcome(CODE)


# ---------- describe ----------


def test_describe_of_a_stranger_is_refused(db):
    jamal = person(db, "Male")
    maria = person(db, "Female", description="Loves hiking")
    replies = describe.handle(db, jamal.phone, [maria.phone])
    assert replies[0].text == templates.describe_not_allowed()


def test_describe_without_a_number(db):
    jamal = person(db, "Male")
    replies = describe.handle(db, jamal.phone, [])
    assert replies[0].text == templates.describe_format_error()


def test_describe_after_a_lookup(db):
    jamal = person(db, "Male")
    maria = person(db, "Female", description="Loves hiking")
    lookup.handle(db, jamal.phone, [maria.phone])
    replies = describe.handle(db, jamal.phone, [maria.phone])
    assert replies[0].text == templates.description_reply(
        first_name(maria), maria.gender, "Loves hiking"
    )


def test_describe_when_nothing_was_written(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    lookup.handle(db, jamal.phone, [maria.phone])
    replies = describe.handle(db, jamal.phone, [maria.phone])
    assert replies[0].text == templates.no_description(first_name(maria))


# ---------- yes ----------


def test_yes_with_nothing_waiting(db):
    maria = person(db, "Female")
    replies = yes.handle(db, maria.phone, [])
    assert replies[0].text == templates.no_requests(CODE)


def test_yes_sends_the_requesters_profile_and_tells_the_requester(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    lookup.handle(db, jamal.phone, [maria.phone])
    replies = yes.handle(db, maria.phone, [])
    assert len(replies) == 2

    # The person who said YES gets the asker's details and a WhatsApp link.
    assert replies[0].to == maria.phone
    assert replies[0].text == (
        templates.profile_details(profile_of(jamal))
        + "\n"
        + templates.whatsapp_line(jamal.phone)
    )

    # The person who asked is told it was accepted, with a link to the accepter.
    assert replies[1].to == jamal.phone
    assert replies[1].text == templates.accepted_notice(maria.name, maria.phone)
# ---------- through the dispatcher (checks the parser hands over the number) ----------


def test_dispatch_routes_a_bare_number_to_lookup(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    replies = dispatch(db, jamal.phone, local(maria))
    assert replies[0].text == templates.profile_details(profile_of(maria))


def test_dispatch_routes_describe(db):
    jamal = person(db, "Male")
    maria = person(db, "Female", description="Loves hiking")
    dispatch(db, jamal.phone, local(maria))
    replies = dispatch(db, jamal.phone, f"DESCRIBE {local(maria)}")
    assert replies[0].text == templates.description_reply(
        first_name(maria), maria.gender, "Loves hiking"
    )


def test_dispatch_routes_yes(db):
    jamal = person(db, "Male")
    maria = person(db, "Female")
    dispatch(db, jamal.phone, local(maria))
    replies = dispatch(db, maria.phone, "YES")
    assert replies[0].text == (
        templates.profile_details(profile_of(jamal))
        + "\n"
        + templates.whatsapp_line(jamal.phone)
    )