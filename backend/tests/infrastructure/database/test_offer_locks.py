"""A group mark and a batch of a search never wait for each other in a circle (RF-24, CB-10).

Two database sessions run at once. Every wait has a limit, and each thread ends before the
test does, so nothing is left open. Offers and profiles are fictional.
"""

import threading

import pytest
from offer_data import LATER, add_profile, make_offer, make_source
from sqlalchemy import Engine, text

from job_helper.infrastructure.database.offers import _MANY_OFFERS_LOCK, PostgresOfferStore

# The longest any wait in this file may take, in seconds.
LIMIT = 5


@pytest.fixture
def store(empty_database):
    return PostgresOfferStore(empty_database)


def _waiting_sessions(engine: Engine) -> int:
    with engine.connect() as connection:
        return connection.execute(
            text(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND wait_event_type = 'Lock'"
            )
        ).scalar_one()


def _wait_until_one_waits(engine: Engine) -> bool:
    release = threading.Event()
    for _ in range(100):
        if _waiting_sessions(engine):
            return True
        release.wait(0.02)
    return False


def test_a_mark_of_several_offers_waits_for_a_batch_and_both_finish(store):
    add_profile(store._engine, "Backend")
    offers = [
        make_offer(title=f"Engineer {n}", company="Example Labs", sources=(make_source(f"o{n}"),))
        for n in range(2)
    ]
    for offer in offers:
        store.add(offer)
    ids = [offer.id for offer in offers]
    batch_open = threading.Event()
    batch_done = threading.Event()
    outcome: dict[str, object] = {}

    def batch() -> None:
        with store.open_batch():
            batch_open.set()
            outcome["mark_waited"] = _wait_until_one_waits(store._engine)
        batch_done.set()

    def mark() -> None:
        outcome["changed"] = store.mark_many(ids, "dismissed", from_status="new", at=LATER)

    holder = threading.Thread(target=batch, daemon=True)
    holder.start()
    assert batch_open.wait(LIMIT)
    marker = threading.Thread(target=mark, daemon=True)
    marker.start()
    holder.join(LIMIT)
    marker.join(LIMIT)

    assert not holder.is_alive() and not marker.is_alive()
    assert outcome["mark_waited"] is True
    assert sorted(outcome["changed"]) == sorted(ids)
    assert batch_done.is_set()
    assert {store.load(offer_id).status for offer_id in ids} == {"dismissed"}


def test_a_batch_waits_for_a_mark_and_then_works_on_what_it_saved(store, empty_database):
    # The opposite order: a mark holds the lock; the batch starts meanwhile and waits.
    add_profile(empty_database, "Backend")
    offer = make_offer(title="Engineer", company="Example Labs", sources=(make_source("o"),))
    store.add(offer)
    mark_holds = threading.Event()
    release_mark = threading.Event()
    outcome: dict[str, object] = {}

    def holding_mark() -> None:
        with empty_database.begin() as connection:
            connection.execute(text(f"SELECT pg_advisory_xact_lock({_MANY_OFFERS_LOCK})"))
            mark_holds.set()
            outcome["released"] = release_mark.wait(LIMIT)

    def batch() -> None:
        with store.open_batch():
            outcome["batch_ran"] = True

    holder = threading.Thread(target=holding_mark, daemon=True)
    holder.start()
    assert mark_holds.wait(LIMIT)
    runner = threading.Thread(target=batch, daemon=True)
    runner.start()
    waited = _wait_until_one_waits(empty_database)
    assert "batch_ran" not in outcome
    release_mark.set()
    holder.join(LIMIT)
    runner.join(LIMIT)

    assert waited is True
    assert outcome == {"released": True, "batch_ran": True}
    assert not runner.is_alive() and not holder.is_alive()
