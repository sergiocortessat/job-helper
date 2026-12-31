"""Decide which database the tests may use."""

from collections.abc import Mapping

from sqlalchemy import make_url

TEST_DATABASE = "job_helper_test"
DEFAULT_TEST_DATABASE_URL = f"postgresql://localhost/{TEST_DATABASE}"
E2E_DATABASE = "job_helper_e2e"
DEFAULT_E2E_DATABASE_URL = f"postgresql://localhost/{E2E_DATABASE}"


def read_test_database_url(environ: Mapping[str, str]) -> str:
    """Return the address for the tests. `DATABASE_URL` is never read: it holds real data."""
    database_url = environ.get("TEST_DATABASE_URL") or DEFAULT_TEST_DATABASE_URL
    require_test_database(make_url(database_url).database)
    return database_url


def require_test_database(name: str | None) -> None:
    """Refuse any database that is not the one for tests."""
    if name != TEST_DATABASE:
        raise RuntimeError(f"The tests only run against {TEST_DATABASE}, not {name}")


def read_e2e_database_url(environ: Mapping[str, str]) -> str:
    """Return the address for the end-to-end tests. `DATABASE_URL` is never read."""
    database_url = environ.get("E2E_DATABASE_URL") or DEFAULT_E2E_DATABASE_URL
    url = make_url(database_url)
    # A parameter such as `?dbname=` replaces the database of the path.
    if url.query:
        raise RuntimeError("E2E_DATABASE_URL does not accept parameters after `?`")
    require_e2e_database(url.database)
    return database_url


def require_e2e_database(name: str | None) -> None:
    """Refuse any database that is not the one for end-to-end tests."""
    if name != E2E_DATABASE:
        raise RuntimeError(f"The end-to-end tests only run against {E2E_DATABASE}, not {name}")
