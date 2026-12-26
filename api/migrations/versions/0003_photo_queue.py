"""Photos that are worked through in the background, and more about each item."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade() -> None:
    time = sa.DateTime(timezone=True)
    for column in (
        sa.Column("is_worn", sa.Boolean()),
        sa.Column("details", sa.JSON()),
        sa.Column("photo_problem", sa.String()),
        sa.Column(
            "needs_check", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("batch_id", sa.String()),
        sa.Column(
            "picture_due", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("picture_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("redrawn_at", time),
        sa.Column("busy_until", time),
    ):
        op.add_column("items", column)
    op.create_index("ix_items_batch_id", "items", ["batch_id"])
    op.add_column(
        "devices",
        sa.Column(
            "gets_outfits", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
    )

    op.create_table(
        "batches",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("owner_id", sa.String(), nullable=False, index=True),
        sa.Column("parts", sa.JSON(), nullable=False),
        sa.Column("tell_by_email", sa.Boolean(), nullable=False),
        sa.Column("tell_by_phone", sa.Boolean(), nullable=False),
        sa.Column("photo_count", sa.Integer(), nullable=False),
        sa.Column("is_complete", sa.Boolean(), nullable=False),
        sa.Column("finished_at", time),
        sa.Column("created_at", time, nullable=False),
    )
    op.create_table(
        "uploads",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("owner_id", sa.String(), nullable=False, index=True),
        sa.Column("batch_id", sa.String(), nullable=False, index=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("busy_until", time),
        sa.Column("failure", sa.String(), nullable=False),
        sa.Column("created_at", time, nullable=False),
    )
