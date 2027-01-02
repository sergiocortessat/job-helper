"""Run the migrations against the connection given from Python, or against `DATABASE_URL`."""

from pathlib import Path

from alembic import context
from sqlalchemy import Connection

# bootstrap also imports every table, so Alembic can compare them with the database.
from job_helper.bootstrap import load_database_url
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.connection import create_database_engine
from job_helper.shared.errors import DatabaseNotConfiguredError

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
# Only the `alembic` command may use `DATABASE_URL`, which holds the real data: `cmd_opts`
# is set only there. Code that forgets the connection, such as a test, must not reach it.
elif context.config.cmd_opts is None:
    raise DatabaseNotConfiguredError(
        'to run migrations from Python, set `config.attributes["connection"]` to an open '
        "connection to the database"
    )
else:
    engine = create_database_engine(load_database_url(BACKEND))
    with engine.connect() as own_connection:
        run_migrations(own_connection)
    engine.dispose()
