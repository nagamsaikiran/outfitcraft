"""The database: PostgreSQL online, or a SQLite file on your own computer."""

import os
from collections.abc import Iterator
from functools import cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, create_engine, func, make_url, select
from sqlalchemy.orm import Session

from app.models import Base


def data_dir() -> Path:
    default = Path(__file__).parent.parent / "data"
    return Path(os.environ.get("DATA_DIR", default))


@cache
def engine() -> Engine:
    if address := os.environ.get("DATABASE_URL"):
        return open_postgres(address)
    data_dir().mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{data_dir() / 'wardrobe.db'}")
    Base.metadata.create_all(engine)
    return engine


def open_postgres(address: str) -> Engine:
    engine = create_engine(
        make_url(address).set(drivername="postgresql+psycopg"),
        # Neon closes its connections when it goes to sleep, so each one is
        # checked before it is used.
        pool_pre_ping=True,
        # Neon's pooled address does not keep prepared statements.
        connect_args={"prepare_threshold": None, "connect_timeout": 15},
    )
    with engine.begin() as connection:
        # During a deploy, two copies of the app can start at once.
        connection.execute(select(func.pg_advisory_xact_lock(1)))
        Base.metadata.create_all(connection)
    return engine


def database_session() -> Iterator[Session]:
    with Session(engine()) as session:
        yield session


DatabaseSession = Annotated[Session, Depends(database_session)]
