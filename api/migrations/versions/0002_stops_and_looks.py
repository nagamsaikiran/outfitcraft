"""Trips with several stops, and outfits chosen for looks."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"

trips = sa.table(
    "trips",
    sa.column("id", sa.String),
    sa.column("place", sa.String),
    sa.column("latitude", sa.Double),
    sa.column("longitude", sa.Double),
    sa.column("first_day", sa.Date),
    sa.column("stops", sa.JSON),
)


def upgrade() -> None:
    op.add_column("day_plans", sa.Column("for_weather", sa.Boolean()))
    for table in ("preferences", "trips"):
        op.add_column(
            table,
            sa.Column(
                "for_weather", sa.Boolean(), nullable=False, server_default=sa.true()
            ),
        )

    op.add_column(
        "trips", sa.Column("stops", sa.JSON(), nullable=False, server_default="[]")
    )
    connection = op.get_bind()
    for trip in connection.execute(sa.select(trips)).all():
        stop = {
            "place": trip.place,
            "latitude": trip.latitude,
            "longitude": trip.longitude,
            "first_day": trip.first_day.isoformat(),
        }
        connection.execute(
            trips.update().where(trips.c.id == trip.id).values(stops=[stop])
        )
    for column in ("place", "latitude", "longitude"):
        op.drop_column("trips", column)
