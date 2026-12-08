"""create interests table

Revision ID: b0fbee09af3a
Revises: 147986616a69
Create Date: 2026-12-06 20:23:16.783128

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b0fbee09af3a'
down_revision: Union[str, Sequence[str], None] = '147986616a69'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""

    op.create_table('interests',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('requester_id', sa.Integer(), nullable=False),
    sa.Column('target_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("status IN ('PENDING', 'ACCEPTED')", name='ck_interests_status'),
    sa.CheckConstraint('requester_id <> target_id', name='ck_interests_not_self'),
    sa.ForeignKeyConstraint(['requester_id'], ['users.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['target_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('requester_id', 'target_id', name='uq_interests_requester_target')
    )
    op.create_index('ix_interests_target_status', 'interests', ['target_id', 'status'], unique=False)
   


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_index('ix_interests_target_status', table_name='interests')
    op.drop_table('interests')

