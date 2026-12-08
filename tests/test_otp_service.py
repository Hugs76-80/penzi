from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models.otp_code import OtpCode
from app.services import otp
from app.services.otp import OtpError, Purpose
from app.utils import security

PHONE = "254711111111"
OTHER = "254722222222"
T0 = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


@pytest.fixture
def fixed_code(monkeypatch):
    monkeypatch.setattr(security, "generate_code", lambda: "123456")


def test_issue_returns_a_code_and_stores_only_its_hash(db):
    outcome = otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    assert outcome.error is None
    assert len(outcome.code) == 6
    row = db.scalar(select(OtpCode))
    assert row.code_hash != outcome.code
    assert len(row.code_hash) == 64


def test_asking_again_within_a_minute_is_refused(db):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    outcome = otp.issue(db, PHONE, Purpose.SIGNUP, T0 + timedelta(seconds=10))
    assert outcome.error == OtpError.TOO_SOON
    assert outcome.retry_after == 50
    assert outcome.code is None


def test_a_new_code_replaces_the_old_one(db, monkeypatch):
    codes = iter(["111111", "222222"])
    monkeypatch.setattr(security, "generate_code", lambda: next(codes))
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    later = T0 + timedelta(seconds=61)
    otp.issue(db, PHONE, Purpose.SIGNUP, later)
    assert otp.check(db, PHONE, Purpose.SIGNUP, "111111", later) == OtpError.WRONG_CODE
    assert otp.check(db, PHONE, Purpose.SIGNUP, "222222", later) is None


def test_no_more_than_five_codes_an_hour(db):
    for n in range(5):
        outcome = otp.issue(db, PHONE, Purpose.SIGNUP, T0 + timedelta(seconds=61 * n))
        assert outcome.error is None
    sixth = otp.issue(db, PHONE, Purpose.SIGNUP, T0 + timedelta(seconds=61 * 5))
    assert sixth.error == OtpError.TOO_MANY


def test_the_right_code_works_once(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    assert otp.check(db, PHONE, Purpose.SIGNUP, "123456", T0) is None
    assert otp.check(db, PHONE, Purpose.SIGNUP, "123456", T0) == OtpError.NO_CODE


def test_spaces_around_the_code_are_ignored(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    assert otp.check(db, PHONE, Purpose.SIGNUP, " 123456 ", T0) is None


def test_a_wrong_code_counts_as_an_attempt(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    assert otp.check(db, PHONE, Purpose.SIGNUP, "000000", T0) == OtpError.WRONG_CODE
    assert db.scalar(select(OtpCode)).attempts == 1


def test_five_wrong_guesses_lock_the_code(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    for _ in range(5):
        assert otp.check(db, PHONE, Purpose.SIGNUP, "000000", T0) == OtpError.WRONG_CODE
    assert otp.check(db, PHONE, Purpose.SIGNUP, "123456", T0) == OtpError.TOO_MANY_ATTEMPTS


def test_a_code_expires_after_five_minutes(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    result = otp.check(db, PHONE, Purpose.SIGNUP, "123456", T0 + timedelta(minutes=6))
    assert result == OtpError.EXPIRED


def test_checking_without_a_code_issued(db):
    assert otp.check(db, PHONE, Purpose.SIGNUP, "123456", T0) == OtpError.NO_CODE


def test_a_signup_code_does_not_work_for_signin(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    assert otp.check(db, PHONE, Purpose.SIGNIN, "123456", T0) == OtpError.NO_CODE


def test_a_code_does_not_work_for_another_phone(db, fixed_code):
    otp.issue(db, PHONE, Purpose.SIGNUP, T0)
    assert otp.check(db, OTHER, Purpose.SIGNUP, "123456", T0) == OtpError.NO_CODE
