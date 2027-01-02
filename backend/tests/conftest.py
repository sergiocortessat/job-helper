"""Shared fixtures: the test database with every migration applied."""

import os
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from alembic.config import Config
from database_guard import TEST_DATABASE, read_test_database_url, require_test_database
from database_rebuild import rebuild_database
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError

from job_helper import bootstrap
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.connection import create_database_engine

BACKEND = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def database_url() -> str:
    return read_test_database_url(os.environ)


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(BACKEND / "alembic.ini")


@pytest.fixture(scope="session")
def engine(database_url: str, alembic_config: Config) -> Iterator[Engine]:
    """The test database, emptied and rebuilt with the migrations."""
    engine = create_database_engine(database_url)
    try:
        connection = engine.connect()
    except OperationalError:
        pytest.fail(
            f"Postgres does not answer or {TEST_DATABASE} does not exist. See docs/COMMANDS.md.",
            pytrace=False,
        )
    with connection:
        rebuild_database(connection, alembic_config, require_test_database)
    yield engine
    engine.dispose()


@pytest.fixture
def empty_database(engine: Engine) -> Engine:
    """The test database without rows."""
    names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} CASCADE"))
    return engine


@pytest.fixture(autouse=True)
def no_real_http(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every test fails on a real HTTP request, so no test reaches a job source or a site.

    A test that needs an answer gives its own fake fetcher or a `httpx.MockTransport`.
    """

    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("A test tried a real HTTP request. Give it a fake instead.")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse)


@pytest.fixture
def api_engines(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Dispose the engines that each started API creates, when the test ends.

    Otherwise their connections stay open until the garbage collector runs, and Postgres
    refuses new ones ("too many clients") in the tests that come after.
    """
    created: list[Engine] = []
    create = bootstrap.create_database_engine

    def recording(url: str) -> Engine:
        engine = create(url)
        created.append(engine)
        return engine

    monkeypatch.setattr(bootstrap, "create_database_engine", recording)
    yield
    for engine in created:
        engine.dispose()
