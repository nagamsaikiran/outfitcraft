from datetime import date

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models import Base, Trip
from app.storage import update_tables


def test_migrations_make_the_tables_the_app_expects() -> None:
    with create_engine("sqlite://").begin() as connection:
        update_tables(connection)

        context = MigrationContext.configure(connection)
        assert compare_metadata(context, Base.metadata) == []


def test_older_trips_keep_their_place() -> None:
    with create_engine("sqlite://").begin() as connection:
        connection.execute(text("CREATE TABLE items (id VARCHAR PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE devices (endpoint VARCHAR)"))
        for table in ("day_plans", "preferences"):
            connection.execute(text(f"CREATE TABLE {table} (owner_id VARCHAR)"))
        connection.execute(
            text(
                "CREATE TABLE trips (id VARCHAR, owner_id VARCHAR, place VARCHAR, "
                "latitude FLOAT, longitude FLOAT, first_day DATE, last_day DATE, "
                "activities JSON, has_laundry BOOLEAN, occasions JSON, packed JSON)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO trips VALUES ('1', 'sam', 'Miami', 25.77, -80.19, "
                "'2027-01-10', '2027-01-14', '[]', 0, '{}', '[]')"
            )
        )

        update_tables(connection)

        trip = Session(connection).get(Trip, "1")
        assert trip.first_day == date(2027, 1, 10)
        assert trip.for_weather
        assert trip.stops == [
            {
                "place": "Miami",
                "latitude": 25.77,
                "longitude": -80.19,
                "first_day": "2027-01-10",
            }
        ]
