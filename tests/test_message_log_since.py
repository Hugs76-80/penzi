from app.models.message_log import Direction
from app.repositories import message_log_repo

ME = "254711111111"
OTHER = "254722222222"


def test_list_since_returns_only_newer_messages_oldest_first(db):
    first = message_log_repo.add(db, ME, Direction.IN, "one")
    message_log_repo.add(db, ME, Direction.OUT, "two")
    message_log_repo.add(db, ME, Direction.IN, "three")
    rows = message_log_repo.list_since(db, ME, first.id)
    assert [r.text for r in rows] == ["two", "three"]


def test_list_since_ignores_other_phones(db):
    message_log_repo.add(db, OTHER, Direction.IN, "not mine")
    mine = message_log_repo.add(db, ME, Direction.IN, "mine")
    assert [r.text for r in message_log_repo.list_since(db, ME, 0)] == ["mine"]
    assert mine.id > 0


def test_list_since_respects_the_limit(db):
    for n in range(5):
        message_log_repo.add(db, ME, Direction.IN, f"m{n}")
    rows = message_log_repo.list_since(db, ME, 0, limit=2)
    assert [r.text for r in rows] == ["m0", "m1"]
