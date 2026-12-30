"""Run the migrations against `DATABASE_URL`, or against the connection a test provides."""

from pathlib import Path

from alembic import context
from sqlalchemy import Connection

# bootstrap also imports every table, so Alembic can compare them with the database.
from job_helper.bootstrap import load_database_url
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.connection import create_database_engine

BACKEND = Path(__file__).resolve().parent.parent


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline mode is not supported: the migrations need a database.")

provided = context.config.attributes.get("connection")
if provided is not None:
    run_migrations(provided)
else:
    engine = create_database_engine(load_database_url(BACKEND))
    with engine.connect() as own_connection:
        run_migrations(own_connection)
    engine.dispose()
