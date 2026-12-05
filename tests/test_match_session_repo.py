from sqlalchemy import func, select

from app.models.match_session import MatchSession
from app.repositories import match_session_repo, user_repo


def add_user(db, phone="254712345678"):
    return user_repo.create(db, phone, "Jamal", 29, "Male", "Mombasa", "Bamburi")


def test_no_bookmark_before_the_first_search(db):
    user = add_user(db)
    assert match_session_repo.get_for_user(db, user.id) is None


def test_first_search_creates_a_bookmark_at_zero(db):
    user = add_user(db)
    entry = match_session_repo.save_search(db, user.id, 26, 30, "Nairobi")
    assert (entry.min_age, entry.max_age, entry.place) == (26, 30, "Nairobi")
    assert entry.sent_count == 0
    assert match_session_repo.get_for_user(db, user.id) is entry


def test_a_new_search_overwrites_the_old_one_and_resets_progress(db):
    user = add_user(db)
    first = match_session_repo.save_search(db, user.id, 26, 30, "Nairobi")
    match_session_repo.record_sent(db, first, 3)
    second = match_session_repo.save_search(db, user.id, 20, 25, "Mombasa")
    assert second.id == first.id
    assert (second.min_age, second.max_age) == (20, 25)
    assert (second.place, second.sent_count) == ("Mombasa", 0)
    assert db.scalar(select(func.count()).select_from(MatchSession)) == 1


def test_record_sent_adds_up(db):
    user = add_user(db)
    entry = match_session_repo.save_search(db, user.id, 26, 30, "Nairobi")
    match_session_repo.record_sent(db, entry, 3)
    match_session_repo.record_sent(db, entry, 2)
    assert entry.sent_count == 5


def test_each_user_has_their_own_bookmark(db):
    jamal = add_user(db)
    other = add_user(db, phone="254722222222")
    match_session_repo.save_search(db, jamal.id, 26, 30, "Nairobi")
    assert match_session_repo.get_for_user(db, other.id) is None