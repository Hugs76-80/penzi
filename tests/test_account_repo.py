from app.repositories import account_repo

PHONE = "254711111111"
EMAIL = "john@example.com"


def test_an_account_can_be_found_by_phone_email_and_id(db):
    account = account_repo.create(db, PHONE, EMAIL)
    assert account_repo.get_by_phone(db, PHONE) == account
    assert account_repo.get_by_email(db, EMAIL) == account
    assert account_repo.get_by_id(db, account.id) == account


def test_unknown_lookups_return_none(db):
    assert account_repo.get_by_phone(db, PHONE) is None
    assert account_repo.get_by_email(db, EMAIL) is None
    assert account_repo.get_by_google_sub(db, "g-1") is None


def test_a_google_id_can_be_linked_and_found(db):
    account = account_repo.create(db, PHONE, EMAIL)
    account_repo.link_google(db, account, "g-1")
    assert account_repo.get_by_google_sub(db, "g-1") == account


def test_an_account_can_be_created_with_a_google_id(db):
    account = account_repo.create(db, PHONE, EMAIL, google_sub="g-2")
    assert account_repo.get_by_google_sub(db, "g-2") == account
