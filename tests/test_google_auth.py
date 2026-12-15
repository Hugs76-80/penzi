from app.config import settings
from app.services import google_auth


def _claims(**overrides):
    claims = {"sub": "1234567890", "email": "mary@gmail.com", "email_verified": True}
    claims.update(overrides)
    return claims


def _stub(monkeypatch, result=None, error=None):
    monkeypatch.setattr(settings, "google_client_id", "client-id.apps.googleusercontent.com")

    def fake_verify(token, request, audience):
        assert audience == "client-id.apps.googleusercontent.com"
        if error:
            raise error
        return result

    monkeypatch.setattr(google_auth.id_token, "verify_oauth2_token", fake_verify)


def test_a_good_token_gives_the_identity(monkeypatch):
    _stub(monkeypatch, result=_claims())
    identity = google_auth.verify("token")
    assert identity == google_auth.GoogleIdentity(sub="1234567890", email="mary@gmail.com")


def test_a_bad_signature_gives_none(monkeypatch):
    _stub(monkeypatch, error=ValueError("bad token"))
    assert google_auth.verify("token") is None


def test_an_unconfirmed_google_email_is_refused(monkeypatch):
    _stub(monkeypatch, result=_claims(email_verified=False))
    assert google_auth.verify("token") is None


def test_no_client_id_means_google_sign_in_is_off(monkeypatch):
    _stub(monkeypatch, result=_claims())
    monkeypatch.setattr(settings, "google_client_id", "")
    assert google_auth.verify("token") is None


def test_an_empty_token_is_refused(monkeypatch):
    _stub(monkeypatch, result=_claims())
    assert google_auth.verify("") is None