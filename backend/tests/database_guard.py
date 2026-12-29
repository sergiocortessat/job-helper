"""Decide which database the tests may use."""

from collections.abc import Mapping

from sqlalchemy import make_url

TEST_DATABASE = "job_helper_test"
DEFAULT_TEST_DATABASE_URL = f"postgresql://localhost/{TEST_DATABASE}"


def read_test_database_url(environ: Mapping[str, str]) -> str:
    """Return the address for the tests. `DATABASE_URL` is never read: it holds real data."""
    database_url = environ.get("TEST_DATABASE_URL") or DEFAULT_TEST_DATABASE_URL
    require_test_database(make_url(database_url).database)
    return database_url


def require_test_database(name: str | None) -> None:
    """Refuse any database that is not the one for tests."""
    if name != TEST_DATABASE:
        raise RuntimeError(f"The tests only run against {TEST_DATABASE}, not {name}")
