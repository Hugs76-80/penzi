from app.models.interest import InterestStatus
from app.repositories import interest_repo
from tests.helpers import add_user


def three_users(db):
    return (
        add_user(db, gender="Male"),
        add_user(db, gender="Female"),
        add_user(db, gender="Female"),
    )


def test_get_returns_none_when_nothing_recorded(db):
    jamal, maria, _ = three_users(db)
    assert interest_repo.get(db, jamal.id, maria.id) is None


def test_create_starts_pending_and_get_finds_it(db):
    jamal, maria, _ = three_users(db)
    created = interest_repo.create(db, jamal.id, maria.id)
    assert created.status == InterestStatus.PENDING.value
    assert interest_repo.get(db, jamal.id, maria.id) == created


def test_get_is_directional(db):
    jamal, maria, _ = three_users(db)
    interest_repo.create(db, jamal.id, maria.id)
    assert interest_repo.get(db, maria.id, jamal.id) is None


def test_latest_pending_is_none_without_requests(db):
    jamal, _, _ = three_users(db)
    assert interest_repo.latest_pending_for(db, jamal.id) is None


def test_latest_pending_picks_the_newest(db):
    jamal, maria, linet = three_users(db)
    interest_repo.create(db, maria.id, jamal.id)
    newest = interest_repo.create(db, linet.id, jamal.id)
    assert interest_repo.latest_pending_for(db, jamal.id) == newest


def test_latest_pending_skips_accepted(db):
    jamal, maria, linet = three_users(db)
    older = interest_repo.create(db, maria.id, jamal.id)
    newer = interest_repo.create(db, linet.id, jamal.id)
    interest_repo.mark_accepted(db, newer)
    assert interest_repo.latest_pending_for(db, jamal.id) == older


def test_mark_accepted_changes_status(db):
    jamal, maria, _ = three_users(db)
    interest = interest_repo.create(db, maria.id, jamal.id)
    interest_repo.mark_accepted(db, interest)
    assert interest.status == InterestStatus.ACCEPTED.value


def test_requester_has_details_of_the_person_they_looked_up(db):
    jamal, maria, _ = three_users(db)
    interest_repo.create(db, jamal.id, maria.id)
    assert interest_repo.has_details_of(db, jamal.id, maria.id) is True


def test_target_has_no_details_of_requester_until_accepting(db):
    jamal, maria, _ = three_users(db)
    interest = interest_repo.create(db, jamal.id, maria.id)
    assert interest_repo.has_details_of(db, maria.id, jamal.id) is False
    interest_repo.mark_accepted(db, interest)
    assert interest_repo.has_details_of(db, maria.id, jamal.id) is True


def test_strangers_have_no_details_of_each_other(db):
    jamal, maria, linet = three_users(db)
    interest_repo.create(db, jamal.id, maria.id)
    assert interest_repo.has_details_of(db, jamal.id, linet.id) is False
