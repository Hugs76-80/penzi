from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models.web_session import WebSession
from app.repositories import account_repo
from app.services import sessions
from app.utils import security

T0 = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


def make_account(db, phone="254711111111", email="john@example.com"):
    return account_repo.create(db, phone, email)


def test_a_token_is_returned_and_only_its_hash_is_stored(db):
    account = make_account(db)
    token = sessions.start(db, account, T0)
    row = db.scalar(select(WebSession))
    assert row.token_hash == security.hash_token(token)
    assert row.token_hash != token


def test_a_valid_token_finds_its_account(db):
    account = make_account(db)
    token = sessions.start(db, account, T0)
    assert sessions.account_for(db, token, T0 + timedelta(hours=1)) == account


def test_an_unknown_token_finds_nothing(db):
    assert sessions.account_for(db, "not-a-real-token", T0) is None


def test_a_token_stops_working_after_thirty_days(db):
    account = make_account(db)
    token = sessions.start(db, account, T0)
    assert sessions.account_for(db, token, T0 + timedelta(days=31)) is None


def test_signing_out_ends_the_session(db):
    account = make_account(db)
    token = sessions.start(db, account, T0)
    sessions.end(db, token, T0)
    assert sessions.account_for(db, token, T0) is None


def test_signing_out_one_browser_leaves_the_other_signed_in(db):
    account = make_account(db)
    phone_token = sessions.start(db, account, T0)
    laptop_token = sessions.start(db, account, T0)
    sessions.end(db, phone_token, T0)
    assert sessions.account_for(db, phone_token, T0) is None
    assert sessions.account_for(db, laptop_token, T0) == account
