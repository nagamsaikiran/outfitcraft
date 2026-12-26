"""Tells a jacket that belongs to the look from one for the weather."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.add_column(
        "day_plans",
        sa.Column(
            "jacket_in_look", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
