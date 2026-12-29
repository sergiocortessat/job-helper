"""Connection to Postgres."""

from sqlalchemy import Engine, create_engine, make_url, text
from sqlalchemy.exc import ArgumentError, SQLAlchemyError

from job_helper.shared.errors import DatabaseNotConfiguredError, DatabaseUnavailableError

_DRIVER = "postgresql+psycopg"
_CONNECT_TIMEOUT_S = 5


def create_database_engine(database_url: str) -> Engine:
    """Create the engine. It does not connect until the first query.

    Query values are hidden from SQLAlchemy's logs and errors, because they hold the CV.
    """
    try:
        url = make_url(database_url)
    except (ArgumentError, ValueError):
        # The cause is dropped on purpose: its text can hold a piece of the password.
        raise DatabaseNotConfiguredError("it is not a valid address") from None
    if url.get_backend_name() != "postgresql":
        raise DatabaseNotConfiguredError("the address must start with postgresql://")
    return create_engine(
        url.set(drivername=_DRIVER),
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": _CONNECT_TIMEOUT_S},
    )


class PostgresProbe:
    """Implements `DatabaseProbe` with a minimal query."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def check(self) -> None:
        """Raise `DatabaseUnavailableError` if Postgres does not answer."""
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError as error:
            raise DatabaseUnavailableError() from error
