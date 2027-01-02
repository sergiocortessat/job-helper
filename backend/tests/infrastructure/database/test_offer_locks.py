"""A group mark and a batch of a search never wait for each other in a circle (RF-24, CB-10).

Two database sessions run at once. Every wait has a limit, and each thread ends before the
test does, so nothing is left open. Offers and profiles are fictional.
"""

import threading

import pytest
from offer_data import LATER, add_profile, make_evaluation, make_offer, make_source
from sqlalchemy import Engine, text

from job_helper.application.offers.mark_offer import mark_offer
from job_helper.application.offers.mark_offers import mark_offers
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


def _dismissed(store, name: str):
    offer = make_offer(
        title=name, company="Example Labs", status="dismissed", sources=(make_source(name),)
    )
    store.add(offer)
    return offer


def test_a_profile_mark_waits_for_a_batch_and_is_not_lost(store, empty_database):
    # The batch of a search goes first; a mark for a profile made meanwhile waits for it.
    profile = add_profile(empty_database, "Backend")
    offer = _dismissed(store, "Engineer 1")
    batch_open = threading.Event()
    batch_done = threading.Event()
    outcome: dict[str, object] = {}

    def batch() -> None:
        with store.open_batch():
            batch_open.set()
            outcome["mark_waited"] = _wait_until_one_waits(empty_database)
        batch_done.set()

    def mark() -> None:
        outcome["marked"] = mark_offer(
            store, offer_id=offer.id, status="new", profile_id=profile.id, now=lambda: LATER
        )

    holder = threading.Thread(target=batch, daemon=True)
    holder.start()
    assert batch_open.wait(LIMIT)
    marker = threading.Thread(target=mark, daemon=True)
    marker.start()
    holder.join(LIMIT)
    marker.join(LIMIT)

    assert not holder.is_alive() and not marker.is_alive()
    assert outcome["mark_waited"] is True
    assert batch_done.is_set()
    assert outcome["marked"].status == "saved"
    assert store.load(offer.id).status == "saved"


def test_a_batch_waits_for_a_mark_that_holds_the_lock_and_then_runs(store, empty_database):
    # The mark goes first: it holds the lock, and the batch waits until the mark is done.
    add_profile(empty_database, "Backend")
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


def test_several_offers_marked_for_a_profile_wait_for_a_batch_and_none_is_lost(
    store, empty_database
):
    # Two offers: one the profile lists as new, one it does not evaluate. Both are marked.
    profile = add_profile(empty_database, "Backend")
    listed = _dismissed(store, "Engineer 1")
    not_evaluated = _dismissed(store, "Engineer 2")
    store.add_evaluation(make_evaluation(listed.id, profile.id))
    batch_open = threading.Event()
    outcome: dict[str, object] = {}

    def batch() -> None:
        with store.open_batch():
            batch_open.set()
            outcome["mark_waited"] = _wait_until_one_waits(empty_database)

    def mark() -> None:
        outcome["marked"] = mark_offers(
            store,
            offer_ids=[listed.id, not_evaluated.id],
            status="new",
            profile_id=profile.id,
            now=lambda: LATER,
        )

    holder = threading.Thread(target=batch, daemon=True)
    holder.start()
    assert batch_open.wait(LIMIT)
    marker = threading.Thread(target=mark, daemon=True)
    marker.start()
    holder.join(LIMIT)
    marker.join(LIMIT)

    assert not holder.is_alive() and not marker.is_alive()
    assert outcome["mark_waited"] is True
    assert sorted(outcome["marked"].changed_ids) == sorted([listed.id, not_evaluated.id])
    assert outcome["marked"].saved_ids == (not_evaluated.id,)
    assert store.load(listed.id).status == "new"
    assert store.load(not_evaluated.id).status == "saved"


def test_a_batch_waits_for_several_profile_marks_that_hold_the_lock(store, empty_database):
    # The marks go first, as one holder; the batch waits for them and then runs.
    add_profile(empty_database, "Backend")
    holds = threading.Event()
    release = threading.Event()
    outcome: dict[str, object] = {}

    def holding_marks() -> None:
        with empty_database.begin() as connection:
            connection.execute(text(f"SELECT pg_advisory_xact_lock({_MANY_OFFERS_LOCK})"))
            holds.set()
            outcome["released"] = release.wait(LIMIT)

    def batch() -> None:
        with store.open_batch():
            outcome["batch_ran"] = True

    holder = threading.Thread(target=holding_marks, daemon=True)
    holder.start()
    assert holds.wait(LIMIT)
    runner = threading.Thread(target=batch, daemon=True)
    runner.start()
    waited = _wait_until_one_waits(empty_database)
    assert "batch_ran" not in outcome
    release.set()
    holder.join(LIMIT)
    runner.join(LIMIT)

    assert waited is True
    assert outcome == {"released": True, "batch_ran": True}
    assert not runner.is_alive() and not holder.is_alive()
