from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Direction(StrEnum):
    IN = "IN"
    OUT = "OUT"


class MessageLog(Base):
    __tablename__ = "message_logs"
    __table_args__ = (
        CheckConstraint("direction IN ('IN', 'OUT')", name="ck_message_logs_direction"),
        Index("ix_message_logs_phone_id", "phone", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    phone: Mapped[str] = mapped_column(String(15))
    direction: Mapped[str] = mapped_column(String(3))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )