import itertools

from fastapi.testclient import TestClient as _TestClient

from app.api.auth_deps import COOKIE_NAME as _COOKIE_NAME
from app.config import settings as _settings
from app.main import app as _app
from app.models.user import RegistrationStage
from app.repositories import account_repo as _account_repo
from app.repositories import user_repo
from app.services import sessions as _sessions
from app.utils.phone import normalize_phone as _normalize_phone

_numbers = itertools.count(1)
ME = "254711111111"


def add_user(
    db,
    *,
    phone=None,
    gender="Female",
    age=28,
    county="Nairobi",
    town="Kasarani",
    stage=RegistrationStage.DETAILS_DONE,
):
    phone = phone or f"2547{next(_numbers):08d}"
    user = user_repo.create(db, phone, "Maria Mwende", age, gender, county, town)
    user.registration_stage = stage.value
    db.flush()
    return user


def add_searcher(db, **overrides):
    values = {
        "phone": ME,
        "gender": "Male",
        "age": 29,
        "county": "Mombasa",
        "town": "Bamburi",
        **overrides,
    }
    return add_user(db, **values)


def add_women(db, count):
    return [add_user(db, age=26 + i % 5) for i in range(count)]


# ---- website sign-in helpers (used by the sms / inbox endpoint tests) ----
GATEWAY_SECRET = "test-gateway-secret"
GATEWAY_HEADERS = {"X-Gateway-Secret": GATEWAY_SECRET}

# Tests always run with a known gateway secret, whatever .env says.
_settings.gateway_secret = GATEWAY_SECRET


def web_client(db, phone: str) -> _TestClient:
    """A browser that is signed in as `phone` (the account is created if needed)."""
    number = _normalize_phone(phone)
    assert number is not None, phone
    account = _account_repo.get_by_phone(db, number) or _account_repo.create(
        db, number, f"{number}@example.com"
    )
    token = _sessions.start(db, account)
    browser = _TestClient(_app)
    browser.cookies.set(_COOKIE_NAME, token)
    return browser
