
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa



revision: str = 'f3bf68d12a88'
down_revision: Union[str, Sequence[str], None] = '04ccdf98f7e8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column("email_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("accounts", "email_verified")
