from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import DataError, IntegrityError

from app.models.account import Account
from app.models.otp_code import OtpCode
from app.models.web_session import WebSession


def in_five_minutes():
    return datetime.now(UTC) + timedelta(minutes=5)


def make_account(**overrides):
    values = {"phone": "254711111111", "email": "john@example.com"}
    values.update(overrides)
    return Account(**values)


def make_otp(**overrides):
    values = {
        "phone": "254711111111",
        "purpose": "SIGNUP",
        "code_hash": "a" * 64,
        "expires_at": in_five_minutes(),
    }
    values.update(overrides)
    return OtpCode(**values)


# ---------- accounts ----------


def test_a_valid_account_is_stored(db):
    account = make_account()
    db.add(account)
    db.flush()
    assert account.id is not None
    assert account.google_sub is None


def test_a_phone_can_only_have_one_account(db):
    db.add(make_account())
    db.add(make_account(email="other@example.com"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_an_email_can_only_have_one_account(db):
    db.add(make_account())
    db.add(make_account(phone="254722222222"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_a_google_id_can_only_have_one_account(db):
    db.add(make_account(google_sub="g-123"))
    db.add(make_account(phone="254722222222", email="b@example.com", google_sub="g-123"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_many_accounts_can_have_no_google_id(db):
    db.add(make_account())
    db.add(make_account(phone="254722222222", email="b@example.com"))
    db.flush()


@pytest.mark.parametrize(
    "phone", ["0711111111", "254211111111", "25471111111", "2547111111111", "abc"]
)
def test_the_database_rejects_a_badly_formed_phone(db, phone):
    db.add(make_account(phone=phone))
    with pytest.raises((IntegrityError, DataError)):
        db.flush()


def test_the_database_rejects_an_uppercase_email(db):
    db.add(make_account(email="John@Example.com"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_the_database_rejects_an_email_without_an_at_sign(db):
    db.add(make_account(email="john.example.com"))
    with pytest.raises(IntegrityError):
        db.flush()


# ---------- otp codes ----------


def test_a_valid_otp_starts_with_no_attempts(db):
    otp = make_otp()
    db.add(otp)
    db.flush()
    assert otp.attempts == 0
    assert otp.used_at is None


def test_the_database_rejects_an_unknown_otp_purpose(db):
    db.add(make_otp(purpose="RESET"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_the_database_rejects_negative_attempts(db):
    db.add(make_otp(attempts=-1))
    with pytest.raises(IntegrityError):
        db.flush()


# ---------- sessions ----------


def test_a_session_token_hash_is_unique(db):
    account = make_account()
    db.add(account)
    db.flush()
    db.add(WebSession(account_id=account.id, token_hash="b" * 64, expires_at=in_five_minutes()))
    db.add(WebSession(account_id=account.id, token_hash="b" * 64, expires_at=in_five_minutes()))
    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_an_account_removes_its_sessions(db):
    account = make_account()
    db.add(account)
    db.flush()
    db.add(WebSession(account_id=account.id, token_hash="c" * 64, expires_at=in_five_minutes()))
    db.flush()
    db.delete(account)
    db.flush()
    assert db.scalar(select(func.count()).select_from(WebSession)) == 0
