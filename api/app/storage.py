"""The database: PostgreSQL online, or a SQLite file on your own computer."""

import os
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import (
    Connection,
    Engine,
    create_engine,
    func,
    inspect,
    make_url,
    select,
)
from sqlalchemy.orm import Session

MIGRATIONS = Path(__file__).parent.parent / "migrations"
FIRST_MIGRATION = "0001"


def data_dir() -> Path:
    default = Path(__file__).parent.parent / "data"
    return Path(os.environ.get("DATA_DIR", default))


@cache
def engine() -> Engine:
    engine = open_database()
    with engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            # During a deploy, two copies of the app can start at once.
            connection.execute(select(func.pg_advisory_xact_lock(1)))
        update_tables(connection)
    return engine


def open_database() -> Engine:
    if address := os.environ.get("DATABASE_URL"):
        return open_postgres(address)
    data_dir().mkdir(parents=True, exist_ok=True)
    return create_engine(f"sqlite:///{data_dir() / 'wardrobe.db'}")


def open_postgres(address: str) -> Engine:
    return create_engine(
        make_url(address).set(drivername="postgresql+psycopg"),
        # Neon closes its connections when it goes to sleep, so each one is
        # checked before it is used.
        pool_pre_ping=True,
        # Neon's pooled address does not keep prepared statements.
        connect_args={"prepare_threshold": None, "connect_timeout": 15},
    )


def update_tables(connection: Connection) -> None:
    """Bring the tables up to date with this version of the app."""
    # Only needed once, so it does not slow down the rest of the app.
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    config.attributes["connection"] = connection
    tables = inspect(connection).get_table_names()
    if "items" in tables and "alembic_version" not in tables:
        # These tables were made before the app kept track of its migrations.
        command.stamp(config, FIRST_MIGRATION)
    command.upgrade(config, "head")


def database_session() -> Iterator[Session]:
    with Session(engine()) as session:
        yield session


DatabaseSession = Annotated[Session, Depends(database_session)]
