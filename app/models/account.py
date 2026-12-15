from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Account(Base):
    """A website account. Created at sign-up, before the SMS profile (users)
    exists. The two are linked by phone number."""

    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("phone", name="uq_accounts_phone"),
        UniqueConstraint("email", name="uq_accounts_email"),
        UniqueConstraint("google_sub", name="uq_accounts_google_sub"),
        CheckConstraint("phone ~ '^254[17][0-9]{8}$'", name="ck_accounts_phone_format"),
        CheckConstraint("email = lower(email)", name="ck_accounts_email_lowercase"),
        CheckConstraint("position('@' in email) > 1", name="ck_accounts_email_has_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(12))
    email: Mapped[str] = mapped_column(String(254))
    google_sub: Mapped[str | None] = mapped_column(String(64))  
    email_verified: Mapped[bool] = mapped_column(Boolean, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
