"""The searches migration, run against the test database only: saved data stays as it was.

The migration adds the table of the searches and the comparison key of the offers. The key
starts empty, and every other saved row stays the same in both directions.
"""

from collections.abc import Iterator
from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from offer_data import LATER, NOW, add_profile, make_evaluation, make_offer
from sqlalchemy import Connection, inspect, text

from job_helper.infrastructure.database.offers import PostgresOfferStore

BEFORE = "a3f9d2c61b47"
TABLES = ("resumes", "search_profiles", "offers", "offer_sources", "evaluations")


@pytest.fixture
def migrations(
    empty_database, alembic_connection: Connection, alembic_config: Config
) -> Iterator[Connection]:
    """The test database with every migration. Whatever the test does, it ends at the head."""
    connection = alembic_connection
    try:
        yield connection
    finally:
        connection.rollback()
        command.upgrade(alembic_config, "head")
        connection.commit()


# The columns of each link that the offer-details migration adds. They go away when it goes
# back, so they are compared by their own test, not here.
DETAIL_COLUMNS = {"worldwide", "regions", "countries", "description", "closes_on"}


def _saved(connection: Connection) -> dict[str, list[dict]]:
    """Every row of the saved tables, without the columns that later migrations add."""
    saved = {}
    for name in TABLES:
        rows = connection.execute(text(f"SELECT * FROM {name} ORDER BY 1, 2")).mappings().all()
        left_out = {"duplicate_key"}
        if name == "offer_sources":
            left_out |= DETAIL_COLUMNS
        saved[name] = [{k: v for k, v in row.items() if k not in left_out} for row in rows]
    return saved


def _comparison_keys(connection: Connection) -> set:
    rows = connection.execute(text("SELECT duplicate_key FROM offers")).scalars().all()
    return set(rows)


def _table_names(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names())


def test_the_searches_migration_keeps_every_saved_row_both_ways(migrations, alembic_config, engine):
    profile = add_profile(engine, "Backend")
    store = PostgresOfferStore(engine)
    offer = make_offer(
        title="Backend engineer",
        company="Example Labs",
        closes_on=date(2027, 2, 1),
        status="dismissed",
        status_changed_at=LATER,
        added_at=NOW,
    )
    store.add(offer)
    store.add_evaluation(make_evaluation(offer.id, profile.id, notices=("Remote only",)))
    before = _saved(migrations)
    assert all(before[name] for name in TABLES), "every saved table needs a row"

    command.downgrade(alembic_config, BEFORE)
    migrations.commit()
    assert "search_runs" not in _table_names(migrations)
    assert _saved(migrations) == before

    command.upgrade(alembic_config, "head")
    migrations.commit()
    assert "search_runs" in _table_names(migrations)
    assert _saved(migrations) == before
    assert _comparison_keys(migrations) == {None}
    runs = migrations.execute(text("SELECT count(*) FROM search_runs")).scalar_one()
    assert runs == 0

    command.downgrade(alembic_config, BEFORE)
    command.upgrade(alembic_config, "head")
    migrations.commit()
    assert _saved(migrations) == before
