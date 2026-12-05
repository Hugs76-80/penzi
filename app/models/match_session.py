from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MatchSession(Base):
    __tablename__ = "match_sessions"
    __table_args__ = (
        CheckConstraint("min_age BETWEEN 18 AND 99", name="ck_match_sessions_min_age"),
        CheckConstraint("max_age BETWEEN 18 AND 99", name="ck_match_sessions_max_age"),
        CheckConstraint("min_age <= max_age", name="ck_match_sessions_age_order"),
        CheckConstraint("sent_count >= 0", name="ck_match_sessions_sent_count"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    min_age: Mapped[int]
    max_age: Mapped[int]
    place: Mapped[str] = mapped_column(String(50))
    sent_count: Mapped[int] = mapped_column(default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )