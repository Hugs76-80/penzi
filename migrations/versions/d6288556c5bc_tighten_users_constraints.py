"""tighten users constraints

Revision ID: d6288556c5bc
Revises: b40941e4017f
Create Date: 2026-12-02 15:27:50.642481

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd6288556c5bc'
down_revision: Union[str, Sequence[str], None] = 'b40941e4017f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column("users", "name", existing_type=sa.String(100), nullable=False)
    op.alter_column("users", "age", existing_type=sa.Integer(), nullable=False)
    op.alter_column("users", "gender", existing_type=sa.String(10), nullable=False)
    op.alter_column("users", "county", existing_type=sa.String(50), nullable=False)
    op.alter_column("users", "town", existing_type=sa.String(50), nullable=False)

    op.create_check_constraint("ck_users_age_range", "users", "age BETWEEN 18 AND 99")
    op.create_check_constraint(
        "ck_users_gender", "users", "gender IN ('Male', 'Female')"
    )
    op.create_check_constraint(
        "ck_users_description_length", "users", "char_length(description) <= 160"
    )
    op.create_check_constraint(
        "ck_users_registration_stage",
        "users",
        "registration_stage IN ('STARTED', 'DETAILS_DONE', 'COMPLETE')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("ck_users_registration_stage", "users", type_="check")
    op.drop_constraint("ck_users_description_length", "users", type_="check")
    op.drop_constraint("ck_users_gender", "users", type_="check")
    op.drop_constraint("ck_users_age_range", "users", type_="check")

    op.alter_column("users", "town", existing_type=sa.String(50), nullable=True)
    op.alter_column("users", "county", existing_type=sa.String(50), nullable=True)
    op.alter_column("users", "gender", existing_type=sa.String(10), nullable=True)
    op.alter_column("users", "age", existing_type=sa.Integer(), nullable=True)
    op.alter_column("users", "name", existing_type=sa.String(100), nullable=True)