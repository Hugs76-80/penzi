from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class RegistrationStage(StrEnum):
    # Defined in order of progress: the repository relies on this order.
    STARTED = "STARTED"
    DETAILS_DONE = "DETAILS_DONE"
    COMPLETE = "COMPLETE"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("age BETWEEN 18 AND 99", name="ck_users_age_range"),
        CheckConstraint("gender IN ('Male', 'Female')", name="ck_users_gender"),
        CheckConstraint(
            "char_length(description) <= 160", name="ck_users_description_length"
        ),
        CheckConstraint(
            "registration_stage IN ('STARTED', 'DETAILS_DONE', 'COMPLETE')",
            name="ck_users_registration_stage",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(15), unique=True, index=True)

    # from: start#name#age#gender#county#town
    name: Mapped[str] = mapped_column(String(100))
    age: Mapped[int]
    gender: Mapped[str] = mapped_column(String(10))
    county: Mapped[str] = mapped_column(String(50))
    town: Mapped[str] = mapped_column(String(50))

    # from: details#education#profession#maritalStatus#religion#ethnicity
    education: Mapped[str | None] = mapped_column(String(50))
    profession: Mapped[str | None] = mapped_column(String(50))
    marital_status: Mapped[str | None] = mapped_column(String(30))
    religion: Mapped[str | None] = mapped_column(String(30))
    ethnicity: Mapped[str | None] = mapped_column(String(50))

    # from: MYSELF ...
    description: Mapped[str | None] = mapped_column(Text)

    registration_stage: Mapped[str] = mapped_column(
        String(20), default=RegistrationStage.STARTED.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )