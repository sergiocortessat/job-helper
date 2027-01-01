"""The offers migration, run against the test database only: saved data stays as it was."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from offer_data import add_cv, add_profile
from sqlalchemy import Connection, Engine, inspect, text

from job_helper.infrastructure.database.base import Base

BEFORE = "d4a7c19e5b02"
TABLES = ("offers", "offer_sources", "evaluations")


@pytest.fixture
def migrations(engine: Engine, alembic_config: Config, empty_database) -> Iterator[Connection]:
    """The test database at the revision before the offers migration, with no rows.

    Whatever the test does, the database is left at the head revision.
    """
    connection = engine.connect()
    alembic_config.attributes["connection"] = connection
    try:
        command.downgrade(alembic_config, BEFORE)
        connection.commit()
        yield connection
    finally:
        connection.rollback()
        command.upgrade(alembic_config, "head")
        connection.commit()
        del alembic_config.attributes["connection"]
        connection.close()


def saved_data(connection: Connection) -> tuple[list, list]:
    """Every saved CV and profile, with the columns that exist before and after the migration."""
    cvs = connection.execute(
        text("SELECT id, name, content, version FROM resumes ORDER BY id")
    ).all()
    profiles = connection.execute(
        text(
            "SELECT id, name, resume_id, work_country, looking_for, version "
            "FROM search_profiles ORDER BY id"
        )
    ).all()
    return [tuple(row) for row in cvs], [tuple(row) for row in profiles]


def table_names(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names())


def test_the_upgrade_keeps_the_saved_cv_and_profile(migrations, alembic_config, engine):
    add_cv(engine)
    add_profile(engine, "Backend")
    before = saved_data(migrations)

    command.upgrade(alembic_config, "head")
    migrations.commit()

    assert set(TABLES) <= table_names(migrations)
    assert saved_data(migrations) == before


def test_the_tables_in_the_code_match_the_database(migrations, alembic_config):
    command.upgrade(alembic_config, "head")
    migrations.commit()
    inspector = inspect(migrations)

    for name in TABLES:
        in_code = {column.name for column in Base.metadata.tables[name].columns}
        in_database = {column["name"] for column in inspector.get_columns(name)}
        assert in_database == in_code, name


def test_the_downgrade_removes_only_the_offer_tables(migrations, alembic_config, engine):
    add_cv(engine)
    add_profile(engine, "Backend")
    command.upgrade(alembic_config, "head")
    migrations.commit()
    with_offers = saved_data(migrations)

    command.downgrade(alembic_config, BEFORE)
    migrations.commit()

    assert not (set(TABLES) & table_names(migrations))
    assert saved_data(migrations) == with_offers


def test_the_upgrade_and_the_downgrade_keep_the_data_both_ways(migrations, alembic_config, engine):
    add_cv(engine)
    before = saved_data(migrations)

    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, BEFORE)
    migrations.commit()

    assert saved_data(migrations) == before
