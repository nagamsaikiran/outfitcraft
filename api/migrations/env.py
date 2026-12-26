"""Runs migrations on the connection of the app, or from the command line."""

from alembic import context

from app.models import Base


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if connection := context.config.attributes.get("connection"):
    run(connection)
else:
    from app.storage import open_database

    with open_database().begin() as connection:
        run(connection)
