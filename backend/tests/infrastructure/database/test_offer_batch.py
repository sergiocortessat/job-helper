"""Saving the answers of a search with the real database: copies, marks and profile edits.

Offers and profiles are fictional. Every wait below has a limit, and no test sleeps for long.
"""

import threading
from dataclasses import replace
from uuid import uuid4

import pytest
from offer_data import LATER, NOW, add_profile, make_offer, make_source
from sqlalchemy import Engine, text

from job_helper.application.search.save_found_offers import save_found_offers
from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.search.duplicates import JoinedOffer, join_saved_offer
from job_helper.domain.search.tally import Tally
from job_helper.infrastructure.database.offers import PostgresOfferStore

# The longest any wait in this file may take, in seconds.
LIMIT = 5


@pytest.fixture
def store(empty_database):
    return PostgresOfferStore(empty_database)


def _found(
    external_id: str,
    *,
    title: str = "Backend developer",
    company: str | None = "Example Labs",
    source: str = "jobicy",
    regions: tuple[str, ...] = ("europe",),
    countries: tuple[str, ...] = (),
    workplace: str = "remote",
) -> FoundOffer:
    origin = OfferSource(
        source=source,
        external_id=external_id,
        page_url=f"https://jobs.example.test/{external_id}",
        apply_url=None,
    )
    return FoundOffer(
        title=title,
        company=company,
        worldwide=False,
        regions=regions,
        countries=countries,
        workplace=workplace,
        description=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        seniority=None,
        contract_type=None,
        posted_on=None,
        closes_on=None,
        source=origin,
    )


def _joined(found: FoundOffer) -> JoinedOffer:
    return JoinedOffer(offer=found, sources=(found.source,))


def _save(store: PostgresOfferStore, profile, *found: FoundOffer) -> Tally:
    tally = Tally()
    saved = save_found_offers(store, profile, found, tally=tally, new_id=uuid4, now=lambda: NOW)
    assert saved is True
    return tally


def _offer_id(store: PostgresOfferStore, profile) -> object:
    listed = store.list_for_profile(profile.id, today=NOW.date())
    assert len(listed) == 1
    return listed[0].id


def _a_session_waits_for_a_lock(engine: Engine) -> bool:
    """Look a few times, with a short pause each time, for a session waiting on a lock."""
    pause = threading.Event()
    for _ in range(100):
        with engine.connect() as connection:
            waiting = connection.execute(
                text(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
            ).scalar_one()
        if waiting:
            return True
        pause.wait(0.02)
    return False


def test_a_mark_made_while_a_batch_holds_the_offer_is_kept_after_the_batch(store):
    profile = add_profile(store._engine, "Backend")
    first = _found("a")
    _save(store, profile, first)
    offer_id = _offer_id(store, profile)
    holding = threading.Event()
    outcome: dict[str, object] = {}

    def mark() -> None:
        assert holding.wait(LIMIT)
        outcome["marked"] = store.mark(offer_id, "dismissed", at=LATER)

    marker = threading.Thread(target=mark, daemon=True)
    marker.start()
    with store.open_batch() as writer:
        copy = writer.find_copy(_joined(first))
        holding.set()
        outcome["mark_waited"] = _a_session_waits_for_a_lock(store._engine)
        second = _found("b", source="himalayas")
        writer.save_joined(join_saved_offer(copy, _joined(second)))
    marker.join(LIMIT)

    assert not marker.is_alive()
    assert outcome == {"marked": True, "mark_waited": True}
    stored = store.load(offer_id)
    assert stored.status == "dismissed"
    assert stored.status_changed_at == LATER
    assert {source.source for source in stored.sources} == {"jobicy", "himalayas"}


def test_a_mark_made_before_a_batch_is_kept_when_the_batch_reads_the_offer(store):
    profile = add_profile(store._engine, "Backend")
    _save(store, profile, _found("a"))
    offer_id = _offer_id(store, profile)
    marked = threading.Event()
    outcome: dict[str, object] = {}

    def mark() -> None:
        outcome["marked"] = store.mark(offer_id, "dismissed", at=LATER)
        marked.set()

    marker = threading.Thread(target=mark, daemon=True)
    marker.start()
    assert marked.wait(LIMIT)
    marker.join(LIMIT)
    tally = _save(store, profile, _found("b", source="himalayas"))

    assert not marker.is_alive()
    assert outcome == {"marked": True}
    assert tally.counts().already_listed == 1
    stored = store.load(offer_id)
    assert (stored.status, stored.status_changed_at) == ("dismissed", LATER)
    assert len(stored.sources) == 2


def test_a_mark_survives_a_search_that_finds_the_offer_in_another_source(store):
    profile = add_profile(store._engine, "Backend")
    _save(store, profile, _found("a", source="jobicy"))
    offer_id = _offer_id(store, profile)
    store.mark(offer_id, "dismissed", at=LATER)

    tally = _save(store, profile, _found("b", source="himalayas"))

    counts = tally.counts()
    assert (counts.already_listed, counts.new, counts.read) == (1, 0, 1)
    stored = store.load(offer_id)
    assert (stored.status, stored.status_changed_at) == ("dismissed", LATER)
    assert {source.source for source in stored.sources} == {"jobicy", "himalayas"}


def test_an_offer_found_first_by_another_profile_is_new_for_the_second(store):
    first_profile = add_profile(store._engine, "Backend")
    second_profile = add_profile(store._engine, "Data")
    found = _found("a")
    _save(store, first_profile, found)

    tally = _save(store, second_profile, found)

    assert (tally.counts().new, tally.counts().already_listed) == (1, 0)
    listed = store.list_for_profile(second_profile.id, today=NOW.date())
    assert [item.id for item in listed] == [_offer_id(store, first_profile)]


def test_an_offer_left_out_by_location_comes_in_when_a_country_is_added(store):
    profile = add_profile(store._engine, "Backend")
    found = _found("a", regions=(), countries=("DE",), workplace="on_site")
    spain_only = replace(profile, search_areas=SearchAreas(False, (), ("ES",)))
    first = _save(store, spain_only, found)
    assert first.counts().excluded_by_rules == 1

    with_germany = replace(profile, version=2, search_areas=SearchAreas(False, (), ("ES", "DE")))
    second = _save(store, with_germany, found)

    assert (second.counts().new, second.counts().excluded_by_rules) == (1, 0)
    listed = store.list_for_profile(profile.id, today=NOW.date())
    assert len(listed) == 1


def test_an_offer_that_leaves_the_list_is_counted_as_excluded_by_rules(store):
    profile = add_profile(store._engine, "Backend")
    found = _found("a", regions=(), countries=("DE",), workplace="on_site")
    with_germany = replace(profile, search_areas=SearchAreas(False, (), ("ES", "DE")))
    _save(store, with_germany, found)
    spain_only = replace(profile, version=2, search_areas=SearchAreas(False, (), ("ES",)))

    tally = _save(store, spain_only, found)

    counts = tally.counts()
    assert (counts.excluded_by_rules, counts.already_listed, counts.new) == (1, 0, 0)
    assert store.list_for_profile(profile.id, today=NOW.date()) == []


# Arrival of a new ad of a dismissed group, and a link found again (Scenarios 5, 13, 14, 17).

JOB_TEXT = " ".join(f"skill{number}" for number in range(100))


COUNTRY_OF = {"Warsaw": "Poland", "Madrid": "Spain", "Lisbon": "Portugal", "Porto": "Portugal"}


def _ad(external_id: str, city: str, *, text: str | None = JOB_TEXT) -> FoundOffer:
    title = f"Backend developer - {city}, {COUNTRY_OF[city]}"
    found = _found(external_id, title=title, regions=("europe",))
    return replace(found, description=text)


def _ids_by_city(store: PostgresOfferStore, profile, city: str) -> list:
    listed = store.list_for_profile(profile.id, today=NOW.date())
    return [item.id for item in listed if city in item.title]


def test_new_city_of_dismissed_group_arrives_dismissed(store):
    # Scenario 13: two ads of the job are dismissed; another city with the same text arrives.
    profile = add_profile(store._engine, "Backend")
    _save(store, profile, _ad("a", "Warsaw"), _ad("b", "Madrid"))
    for offer_id in _ids_by_city(store, profile, "Warsaw") + _ids_by_city(store, profile, "Madrid"):
        store.mark(offer_id, "dismissed", at=LATER)

    tally = _save(store, profile, _ad("c", "Lisbon"))

    assert (tally.counts().new, tally.counts().excluded_by_rules) == (0, 1)
    [arrived] = _ids_by_city(store, profile, "Lisbon")
    assert store.load(arrived).status == "dismissed"


def test_new_city_after_applying_one_ad_is_new(store):
    # Scenario 14: one ad of the group is applied and the rest dismissed.
    profile = add_profile(store._engine, "Backend")
    _save(store, profile, _ad("a", "Warsaw"), _ad("b", "Madrid"))
    store.mark(_ids_by_city(store, profile, "Warsaw")[0], "applied", at=LATER)
    store.mark(_ids_by_city(store, profile, "Madrid")[0], "dismissed", at=LATER)

    tally = _save(store, profile, _ad("c", "Lisbon"))

    assert tally.counts().new == 1
    [arrived] = _ids_by_city(store, profile, "Lisbon")
    assert store.load(arrived).status == "new"


def test_other_or_missing_text_arrives_new(store):
    # Scenario 17: a fully dismissed group; an ad with another text, or none, is not dismissed.
    profile = add_profile(store._engine, "Backend")
    _save(store, profile, _ad("a", "Warsaw"), _ad("b", "Madrid"))
    for city in ("Warsaw", "Madrid"):
        store.mark(_ids_by_city(store, profile, city)[0], "dismissed", at=LATER)

    other = _save(store, profile, _ad("c", "Lisbon", text="A different job. " * 30))
    without = _save(store, profile, _ad("d", "Porto", text=None))

    assert (other.counts().new, without.counts().new) == (1, 1)
    for city in ("Lisbon", "Porto"):
        [arrived] = _ids_by_city(store, profile, city)
        assert store.load(arrived).status == "new"


def test_a_link_found_again_gets_its_details_and_no_place_is_lost(store):
    # Scenario 5: an offer with two unknown links; a search finds one of them again.
    profile = add_profile(store._engine, "Backend")
    offer = make_offer(
        title="Software Engineer - Warsaw, Poland",
        company="Example Labs",
        regions=("europe",),
        countries=("PL",),
        description="Must be based in Poland.",
        sources=(make_source("link-a"), make_source("link-b")),
    )
    store.add(offer)

    found = _found("link-a", source="example-board", regions=("europe",), countries=("ES",))
    _save(store, profile, found)

    stored = store.load(offer.id)
    by_id = {source.external_id: source for source in stored.sources}
    assert by_id["link-a"].details is not None
    assert by_id["link-a"].details.countries == ("ES",)
    assert by_id["link-b"].details is None
    assert "PL" in stored.countries
    assert "ES" in stored.countries
