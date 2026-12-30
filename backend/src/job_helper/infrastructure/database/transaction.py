"""One transaction, with its failures translated to the error catalogue."""

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from sqlalchemy import Engine
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from sqlalchemy.orm import Session

from job_helper.shared.errors import DatabaseRejectedDataError, DatabaseUnavailableError


@contextmanager
def transaction(engine: Engine) -> Iterator[Session]:
    """Open a session, commit at the end and roll back if anything fails."""
    try:
        with Session(engine) as session, session.begin():
            yield session
    except (OperationalError, InterfaceError) as error:
        raise DatabaseUnavailableError() from error
    except DBAPIError as error:
        # The cause is dropped on purpose: Postgres writes the rejected row in its message.
        raise DatabaseRejectedDataError(_constraint_name(error)) from None


def _constraint_name(error: DBAPIError) -> str | None:
    original = error.orig
    return original.diag.constraint_name if isinstance(original, psycopg.Error) else None
