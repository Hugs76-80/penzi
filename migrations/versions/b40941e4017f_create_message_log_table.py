"""create message_log table

Revision ID: b40941e4017f
Revises: fd08062da1b5
Create Date: 2026-12-02 13:04:09.792366

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa



revision: str = 'b40941e4017f'
down_revision: Union[str, Sequence[str], None] = 'fd08062da1b5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    
    op.create_table('message_logs',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('phone', sa.String(length=15), nullable=False),
    sa.Column('direction', sa.String(length=3), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("direction IN ('IN', 'OUT')", name='ck_message_logs_direction'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_message_logs_phone_id', 'message_logs', ['phone', 'id'], unique=False)
    


def downgrade() -> None:
    """Downgrade schema."""
    
    op.drop_index('ix_message_logs_phone_id', table_name='message_logs')
    op.drop_table('message_logs')
    
