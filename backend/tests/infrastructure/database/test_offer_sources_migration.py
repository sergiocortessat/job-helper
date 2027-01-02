"""The offer-details migration, run against the test database only (Scenario 4, RF-08).

The offers are saved at the head revision, the migration goes down and up again. Single
links get the values of their offer, links of offers with several stay unknown, and no
saved value is lost either way.
"""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from offer_data import LATER, add_profile, make_evaluation, make_offer, make_source
from sqlalchemy import Connection, text

from job_helper.domain.offers.offer import CopyDetails, OfferSource
from job_helper.infrastructure.database.offers import PostgresOfferStore

BEFORE = "6e1b8d4f92ac"
DETAILS = ("worldwide", "regions", "countries", "description", "closes_on")


@pytest.fixture
def migrated(
    empty_database, alembic_connection: Connection, alembic_config: Config
) -> Iterator[Connection]:
    """The test database at the head revision, left at the head whatever the test does."""
    connection = alembic_connection
    try:
        yield connection
    finally:
        connection.rollback()
        command.upgrade(alembic_config, "head")
        connection.commit()


def _linked(
    external_id: str,
    countries: tuple[str, ...],
    text_value: str,
    regions: tuple[str, ...] = (),
) -> OfferSource:
    return replace(
        make_source(external_id),
        details=CopyDetails(
            worldwide=False,
            regions=regions,
            countries=countries,
            description=text_value,
            closes_on=date(2027, 2, 1),
        ),
    )


def _rows(connection: Connection) -> dict[str, list[dict]]:
    """Every saved offer and link, with the columns the migration does not add."""
    offers = connection.execute(
        text(
            "SELECT id, title, company, worldwide, regions, countries, description, closes_on,"
            " status, status_changed_at FROM offers ORDER BY id"
        )
    ).mappings()
    links = connection.execute(
        text(
            "SELECT offer_id, source, external_id, page_url, apply_url FROM offer_sources"
            " ORDER BY offer_id, source, external_id"
        )
    ).mappings()
    return {"offers": [dict(row) for row in offers], "links": [dict(row) for row in links]}


def _details_of(connection: Connection) -> dict[str, dict]:
    rows = connection.execute(
        text("SELECT external_id, " + ", ".join(DETAILS) + " FROM offer_sources")
    ).mappings()
    return {row["external_id"]: dict(row) for row in rows}


def test_a_single_link_gets_the_values_of_its_offer_and_several_stay_unknown(
    migrated, alembic_config, engine
):
    profile = add_profile(engine, "Backend")
    store = PostgresOfferStore(engine)
    single = make_offer(
        title="Single link",
        regions=("europe",),
        countries=("PL",),
        description="Must be based in Poland.",
        closes_on=date(2027, 2, 1),
        status="dismissed",
        status_changed_at=LATER,
        sources=(_linked("single", ("PL",), "Must be based in Poland.", ("europe",)),),
    )
    several = make_offer(
        title="Several links",
        company="Example Labs",
        regions=("europe",),
        countries=("ES", "DE"),
        description="Must be based in Spain.",
        closes_on=None,
        sources=(
            _linked("es", ("ES",), "Must be based in Spain.", ("europe",)),
            _linked("de", ("DE",), "Must be based in Germany.", ("europe",)),
        ),
    )
    for offer in (single, several):
        store.add(offer)
    store.add_evaluation(make_evaluation(several.id, profile.id))
    before = _rows(migrated)

    command.downgrade(alembic_config, BEFORE)
    migrated.commit()
    command.upgrade(alembic_config, "head")
    migrated.commit()

    details = _details_of(migrated)
    assert details["single"] == {
        "external_id": "single",
        "worldwide": False,
        "regions": ["europe"],
        "countries": ["PL"],
        "description": "Must be based in Poland.",
        "closes_on": date(2027, 2, 1),
    }
    for link in ("es", "de"):
        assert [details[link][name] for name in DETAILS] == [None] * len(DETAILS)
    assert _rows(migrated) == before


def test_going_down_and_up_loses_no_saved_value(migrated, alembic_config, engine):
    store = PostgresOfferStore(engine)
    offer = make_offer(
        title="Kept",
        company="Example Labs",
        description="Full text.",
        regions=("europe",),
        sources=(_linked("kept", ("ES",), "Full text.", ("europe",)),),
    )
    store.add(offer)
    before = _rows(migrated)

    command.downgrade(alembic_config, BEFORE)
    migrated.commit()
    down = _rows(migrated)
    command.upgrade(alembic_config, "head")
    migrated.commit()

    assert down == before
    assert _rows(migrated) == before
    assert _details_of(migrated)["kept"]["description"] == "Full text."
