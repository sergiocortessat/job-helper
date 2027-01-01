"""The migration that makes the work country optional, run against the test database only."""

from collections.abc import Iterator
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import IntegrityError

BEFORE = "8c41f2a7d5e3"
HEAD = "d4a7c19e5b02"
TITLES = '[{"title": "Backend developer", "synonyms": []}]'


@pytest.fixture
def migrations(engine: Engine, alembic_config: Config, empty_database) -> Iterator[Connection]:
    """The test database at the revision before the migration, with no rows.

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


def add_profile(connection: Connection, country: str | None) -> None:
    """Insert a profile with the columns of the old revision, with one CV shared by all."""
    cv = connection.execute(text("SELECT id FROM resumes LIMIT 1")).scalar()
    if cv is None:
        cv = uuid4()
        connection.execute(
            text(
                "INSERT INTO resumes (id, name, content, version, created_at, updated_at) "
                "VALUES (:id, 'CV', '{}', 1, now(), now())"
            ),
            {"id": cv},
        )
    connection.execute(
        text(
            "INSERT INTO search_profiles (id, name, resume_id, work_country, job_titles, "
            "filters, search_areas, looking_for, version, created_at, updated_at) "
            "VALUES (:id, :name, :cv, :country, CAST(:titles AS jsonb), '{}', '{}', '', 1, "
            "now(), now())"
        ),
        {
            "id": uuid4(),
            "name": f"Profile {uuid4()}",
            "cv": cv,
            "country": country,
            "titles": TITLES,
        },
    )


def countries(connection: Connection) -> list[str | None]:
    rows = connection.execute(
        text("SELECT work_country FROM search_profiles ORDER BY work_country NULLS LAST")
    )
    return [row[0] for row in rows]


def is_nullable(connection: Connection) -> str:
    return connection.execute(
        text(
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_name = 'search_profiles' AND column_name = 'work_country'"
        )
    ).scalar_one()


def test_upgrade_keeps_an_existing_country_and_then_accepts_null(migrations, alembic_config):
    add_profile(migrations, "ES")
    migrations.commit()

    command.upgrade(alembic_config, HEAD)
    migrations.commit()
    assert countries(migrations) == ["ES"]
    assert is_nullable(migrations) == "YES"

    add_profile(migrations, None)
    migrations.commit()
    assert countries(migrations) == ["ES", None]


def test_upgrade_still_refuses_a_lowercase_code(migrations, alembic_config):
    command.upgrade(alembic_config, HEAD)
    migrations.commit()

    with pytest.raises(IntegrityError):
        add_profile(migrations, "es")
    migrations.rollback()
    assert countries(migrations) == []


def test_downgrade_fails_with_a_null_country_and_loses_nothing(migrations, alembic_config):
    command.upgrade(alembic_config, HEAD)
    add_profile(migrations, "ES")
    add_profile(migrations, None)
    migrations.commit()

    with pytest.raises(IntegrityError):
        command.downgrade(alembic_config, BEFORE)
    migrations.rollback()

    assert countries(migrations) == ["ES", None]
    assert is_nullable(migrations) == "YES"


def test_downgrade_works_when_every_profile_has_a_country(migrations, alembic_config):
    command.upgrade(alembic_config, HEAD)
    add_profile(migrations, "ES")
    add_profile(migrations, "PL")
    migrations.commit()

    command.downgrade(alembic_config, BEFORE)
    migrations.commit()

    assert countries(migrations) == ["ES", "PL"]
    assert is_nullable(migrations) == "NO"
