"""Empty a test database and apply every migration to it."""

from collections.abc import Callable

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, text


def rebuild_database(
    connection: Connection, config: Config, require_database: Callable[[str | None], None]
) -> None:
    """Delete every table and create them again.

    `require_database` receives the name of the database that answered and raises if it is
    not the expected one. It runs before anything is changed.
    """
    require_database(connection.scalar(text("SELECT current_database()")))
    connection.execute(text("DROP SCHEMA public CASCADE"))
    connection.execute(text("CREATE SCHEMA public"))
    connection.commit()
    # With a connection, `migrations/env.py` does not read `backend/.env`.
    config.attributes["connection"] = connection
    try:
        command.upgrade(config, "head")
        connection.commit()
    finally:
        config.attributes.pop("connection", None)
