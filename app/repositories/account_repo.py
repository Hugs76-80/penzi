from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.account import Account


def get_by_id(db: Session, account_id: int) -> Account | None:
    return db.get(Account, account_id)


def get_by_phone(db: Session, phone: str) -> Account | None:
    return db.scalar(select(Account).where(Account.phone == phone))


def get_by_email(db: Session, email: str) -> Account | None:
    return db.scalar(select(Account).where(Account.email == email))


def get_by_google_sub(db: Session, google_sub: str) -> Account | None:
    return db.scalar(select(Account).where(Account.google_sub == google_sub))


def create(db: Session, phone: str, email: str, google_sub: str | None = None) -> Account:
    account = Account(phone=phone, email=email, google_sub=google_sub)
    db.add(account)
    db.flush()
    return account


def link_google(db: Session, account: Account, google_sub: str) -> None:
    account.google_sub = google_sub
    db.flush()

