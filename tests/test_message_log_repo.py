from app.models.message_log import Direction
from app.repositories import message_log_repo

PHONE = "254712345678"
OTHER = "254799999999"


def test_add_stores_a_row(db):
    entry = message_log_repo.add(db, PHONE, Direction.IN, "start#a#30#Male#b#c")
    assert entry.id is not None
    assert (entry.phone, entry.direction, entry.text) == (PHONE, "IN", "start#a#30#Male#b#c")


def test_list_returns_one_phone_oldest_first(db):
    message_log_repo.add(db, PHONE, Direction.IN, "one")
    message_log_repo.add(db, OTHER, Direction.IN, "not mine")
    message_log_repo.add(db, PHONE, Direction.OUT, "two")
    rows = message_log_repo.list_for_phone(db, PHONE)
    assert [r.text for r in rows] == ["one", "two"]


def test_list_limit_keeps_the_latest(db):
    for i in range(5):
        message_log_repo.add(db, PHONE, Direction.IN, f"m{i}")
    rows = message_log_repo.list_for_phone(db, PHONE, limit=2)
    assert [r.text for r in rows] == ["m3", "m4"]