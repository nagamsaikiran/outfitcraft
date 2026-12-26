"""Outfits tried on with a photo of oneself."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    time = sa.DateTime(timezone=True)
    op.create_table(
        "body_photos",
        sa.Column("owner_id", sa.String(), primary_key=True),
        sa.Column("id", sa.String(), nullable=False),
    )
    op.create_table(
        "try_ons",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("owner_id", sa.String(), nullable=False, index=True),
        sa.Column("item_ids", sa.JSON(), nullable=False),
        sa.Column("is_due", sa.Boolean(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("busy_until", time),
        sa.Column("failure", sa.String(), nullable=False),
        sa.Column("picture_version", sa.Integer(), nullable=False),
        sa.Column("made_at", time),
        sa.Column("created_at", time, nullable=False),
    )
