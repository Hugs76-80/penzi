import pytest

from app.config import settings
from app.services import notify


@pytest.fixture(autouse=True)
def clean_outbox():
    notify.outbox.clear()
    yield
    notify.outbox.clear()


def test_a_fake_sms_lands_in_the_outbox():
    notify.send_sms("254711111111", "hello")
    assert notify.outbox == [notify.Message("sms", "254711111111", "", "hello")]


def test_a_fake_email_lands_in_the_outbox():
    notify.send_email("a@example.com", "Welcome", "Karibu")
    assert notify.outbox == [notify.Message("email", "a@example.com", "Welcome", "Karibu")]


def test_the_outbox_keeps_only_the_latest_hundred():
    for n in range(105):
        notify.send_sms("254711111111", f"m{n}")
    assert len(notify.outbox) == 100
    assert notify.outbox[-1].text == "m104"


def test_a_backend_that_does_not_exist_yet_is_refused(monkeypatch):
    monkeypatch.setattr(settings, "sms_gateway", "onfon")
    with pytest.raises(NotImplementedError):
        notify.send_sms("254711111111", "hello")
