from app.services import auth
from app.services.auth import AuthError
from app.services.google_auth import GoogleIdentity

PHONE = "254722000111"
GOOGLE = GoogleIdentity(sub="google-sub-1", email="mary@gmail.com")


def _signup_code(db, phone=PHONE, email="typed@example.com"):
    outcome = auth.request_signup_code(db, phone, email)
    assert outcome.error is None
    return outcome.code


def _google_signup(db):
    code = _signup_code(db, email=GOOGLE.email)
    return auth.verify_signup(db, PHONE, code, GOOGLE.email, google=GOOGLE)


def test_google_signup_creates_a_verified_linked_account(db):
    result = _google_signup(db)
    assert result.error is None
    assert result.token
    assert result.account.google_sub == "google-sub-1"
    assert result.account.email == "mary@gmail.com"
    assert result.account.email_verified is True


def test_the_google_email_replaces_whatever_was_typed(db):
    code = _signup_code(db, email="someone.else@example.com")
    result = auth.verify_signup(
        db, PHONE, code, "someone.else@example.com", google=GOOGLE
    )
    assert result.error is None
    assert result.account.email == "mary@gmail.com"


def test_a_typed_email_signup_is_not_marked_verified(db):
    code = _signup_code(db, email="typed@example.com")
    result = auth.verify_signup(db, PHONE, code, "typed@example.com")
    assert result.error is None
    db.refresh(result.account)
    assert result.account.google_sub is None
    assert result.account.email_verified is False


def test_the_same_google_person_cannot_sign_up_twice(db):
    assert _google_signup(db).error is None
    # Same Google person (same sub), but their Google email has since changed.
    changed = GoogleIdentity(sub=GOOGLE.sub, email="mary.new@gmail.com")
    other = "254722000222"
    code = _signup_code(db, phone=other, email=changed.email)
    again = auth.verify_signup(db, other, code, changed.email, google=changed)
    assert again.error == AuthError.ACCOUNT_EXISTS


def test_google_signin_finds_the_linked_account(db):
    created = _google_signup(db)
    result = auth.signin_with_google(db, GOOGLE)
    assert result.error is None
    assert result.token
    assert result.account.id == created.account.id


def test_google_signin_with_an_unknown_person_is_refused(db):
    result = auth.signin_with_google(db, GOOGLE)
    assert result.error == AuthError.NO_ACCOUNT


def test_google_signin_never_matches_on_email_alone(db):
    # A typed-email account that happens to use the same address as the Google user.
    code = _signup_code(db, email=GOOGLE.email)
    auth.verify_signup(db, PHONE, code, GOOGLE.email)
    result = auth.signin_with_google(db, GOOGLE)
    assert result.error == AuthError.PHONE_ACCOUNT