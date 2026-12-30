"""Shared fixtures: the test database with every migration applied."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from database_guard import TEST_DATABASE, read_test_database_url, require_test_database
from sqlalchemy import Engine, text
from sqlalchemy.exc import OperationalError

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
        require_test_database(connection.scalar(text("SELECT current_database()")))
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        connection.commit()
        alembic_config.attributes["connection"] = connection
        command.upgrade(alembic_config, "head")
        connection.commit()
        del alembic_config.attributes["connection"]
    yield engine
    engine.dispose()


@pytest.fixture
def empty_database(engine: Engine) -> Engine:
    """The test database without rows."""
    names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} CASCADE"))
    return engine
