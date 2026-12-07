from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class InterestStatus(StrEnum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"


class Interest(Base):
    __tablename__ = "interests"
    __table_args__ = (
        UniqueConstraint(
            "requester_id", "target_id", name="uq_interests_requester_target"
        ),
        CheckConstraint("requester_id <> target_id", name="ck_interests_not_self"),
        CheckConstraint(
            "status IN ('PENDING', 'ACCEPTED')", name="ck_interests_status"
        ),
        Index("ix_interests_target_status", "target_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    requester_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    target_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(
        String(10), default=InterestStatus.PENDING.value
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )