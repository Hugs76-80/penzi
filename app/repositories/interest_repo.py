from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models.interest import Interest, InterestStatus


def get(db: Session, requester_id: int, target_id: int) -> Interest | None:
    """The interest from requester to target, if one exists."""
    return db.scalar(
        select(Interest).where(
            Interest.requester_id == requester_id,
            Interest.target_id == target_id,
        )
    )


def create(db: Session, requester_id: int, target_id: int) -> Interest:
    """Record a new PENDING interest. Caller must check it does not exist."""
    interest = Interest(requester_id=requester_id, target_id=target_id)
    db.add(interest)
    db.flush()  # autoflush is off, so flush explicitly
    return interest


def latest_pending_for(db: Session, target_id: int) -> Interest | None:
    """The newest request still waiting for this person (highest id)."""
    return db.scalar(
        select(Interest)
        .where(
            Interest.target_id == target_id,
            Interest.status == InterestStatus.PENDING.value,
        )
        .order_by(Interest.id.desc())
        .limit(1)
    )


def mark_accepted(db: Session, interest: Interest) -> None:
    interest.status = InterestStatus.ACCEPTED.value
    db.flush()


def has_details_of(db: Session, viewer_id: int, other_id: int) -> bool:
    """True if viewer was given other's details: viewer looked them up,
    or other's request to viewer was accepted by viewer."""
    found = db.scalar(
        select(Interest.id)
        .where(
            or_(
                (Interest.requester_id == viewer_id) & (Interest.target_id == other_id),
                (Interest.requester_id == other_id)
                & (Interest.target_id == viewer_id)
                & (Interest.status == InterestStatus.ACCEPTED.value),
            )
        )
        .limit(1)
    )
    return found is not None
