"""The offer store with the real database: what is kept, listed and marked."""

from datetime import date
from uuid import uuid4

import pytest
from offer_data import (
    LATER,
    NOW,
    add_profile,
    count_rows,
    make_evaluation,
    make_offer,
    make_source,
)
from sqlalchemy import text

from job_helper.infrastructure.database.offers import PostgresOfferStore
from job_helper.shared.errors import DatabaseRejectedDataError


@pytest.fixture
def store(empty_database):
    return PostgresOfferStore(empty_database)


def test_an_offer_with_only_a_title_reads_back_the_same(store):
    offer = make_offer(
        sources=(
            make_source("job-1"),
            make_source("job-2", apply_url="https://apply.example.test/2"),
        )
    )
    store.add(offer)

    assert store.load(offer.id) == offer


def test_a_full_offer_reads_back_the_same(store):
    offer = make_offer(
        company="Example Labs",
        description="Build the API.\nWrite the tests.",
        workplace="hybrid",
        salary_min=40000.0,
        salary_max=60000.0,
        salary_currency="EUR",
        salary_period="annual",
        seniority="senior",
        contract_type="permanent",
        posted_on=date(2026, 12, 20),
        closes_on=date(2027, 2, 1),
        sources=(make_source("job-1", apply_url="https://apply.example.test/1"),),
    )
    store.add(offer)

    assert store.load(offer.id) == offer


@pytest.mark.parametrize(
    "places",
    [
        {"worldwide": True, "regions": (), "countries": ()},
        {"worldwide": False, "regions": (), "countries": ()},
        {"worldwide": False, "regions": ("europe",), "countries": ()},
    ],
    ids=["anywhere", "source gave no places", "region kept as a region"],
)
def test_places_are_kept_as_given(store, places):
    offer = make_offer(**places)
    store.add(offer)

    loaded = store.load(offer.id)

    assert (loaded.worldwide, loaded.regions, loaded.countries) == (
        places["worldwide"],
        places["regions"],
        places["countries"],
    )


def test_an_amount_without_currency_or_period_is_kept_with_nulls(store):
    offer = make_offer(
        salary_min=40000.0, salary_max=None, salary_currency=None, salary_period=None
    )
    store.add(offer)

    loaded = store.load(offer.id)

    assert (loaded.salary_min, loaded.salary_max) == (40000.0, None)
    assert (loaded.salary_currency, loaded.salary_period) == (None, None)


def test_the_same_source_and_id_is_stored_once(store):
    offer = make_offer(sources=(make_source("job-1"), make_source("job-1")))

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add(offer)

    assert caught.value.constraint == "pk_offer_sources"
    assert store.load(offer.id) is None


def test_the_same_source_and_id_cannot_be_saved_for_another_offer(store):
    store.add(make_offer(sources=(make_source("job-1"),)))

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add(make_offer(sources=(make_source("job-1"),)))

    assert caught.value.constraint == "pk_offer_sources"
    assert count_rows(store._engine, "offers") == 1


def test_the_same_id_in_another_source_is_allowed(store):
    offer = make_offer(sources=(make_source("job-1"), make_source("job-1", source="other-board")))
    store.add(offer)

    assert [item.source for item in store.load(offer.id).sources] == [
        "example-board",
        "other-board",
    ]


def test_a_new_offer_is_listed_only_for_a_profile_it_passed(store):
    profile = add_profile(store._engine, "Backend")
    other = add_profile(store._engine, "Data")
    passed = make_offer(title="Passed", added_at=NOW)
    failed = make_offer(title="Failed", added_at=NOW)
    unscored = make_offer(title="Unscored", added_at=NOW)
    only_other = make_offer(title="Only other", added_at=NOW)
    for offer in (passed, failed, unscored, only_other):
        store.add(offer)
    store.add_evaluation(make_evaluation(passed.id, profile.id, notices=("Remote only",)))
    store.add_evaluation(
        make_evaluation(failed.id, profile.id, passed=False, excluded_rule="excluded_word")
    )
    store.add_evaluation(make_evaluation(only_other.id, other.id))

    listed = store.list_for_profile(profile.id, today=NOW.date())

    assert [item.id for item in listed] == [passed.id]
    assert listed[0].notices == ("Remote only",)


def test_an_offer_that_is_not_new_is_listed_whatever_the_profile_decided(store):
    profile = add_profile(store._engine, "Backend")
    applied = make_offer(status="applied", status_changed_at=NOW)
    store.add(applied)
    store.add_evaluation(
        make_evaluation(applied.id, profile.id, passed=False, excluded_rule="excluded_word")
    )
    unscored = make_offer(status="dismissed", status_changed_at=NOW)
    store.add(unscored)

    listed = {item.id: item for item in store.list_for_profile(profile.id, today=NOW.date())}

    assert set(listed) == {applied.id, unscored.id}
    assert listed[applied.id].notices == ()
    assert listed[unscored.id].notices == ()


def test_the_list_is_newest_saved_first(store):
    profile = add_profile(store._engine, "Backend")
    older = make_offer(added_at=NOW)
    newer = make_offer(added_at=LATER)
    store.add(older)
    store.add(newer)
    store.add_evaluation(make_evaluation(older.id, profile.id))
    store.add_evaluation(make_evaluation(newer.id, profile.id))

    assert [item.id for item in store.list_for_profile(profile.id, today=NOW.date())] == [
        newer.id,
        older.id,
    ]


def test_marking_changes_the_status_and_its_date(store):
    offer = make_offer(status_changed_at=NOW)
    store.add(offer)

    assert store.mark(offer.id, "applied", at=LATER) is True

    loaded = store.load(offer.id)
    assert (loaded.status, loaded.status_changed_at) == ("applied", LATER)


def test_marking_the_same_status_changes_nothing_not_even_the_date(store):
    offer = make_offer(status="applied", status_changed_at=NOW)
    store.add(offer)

    assert store.mark(offer.id, "applied", at=LATER) is True

    assert store.load(offer.id) == offer


def test_any_status_moves_to_any_other_including_new(store):
    offer = make_offer(status_changed_at=NOW)
    store.add(offer)

    for status in ("dismissed", "new", "rejected", "saved"):
        assert store.mark(offer.id, status, at=LATER) is True
        assert store.load(offer.id).status == status


def test_marking_a_missing_offer_says_so(store):
    assert store.mark(uuid4(), "applied", at=LATER) is False


def test_deleting_a_profile_removes_its_evaluations_and_keeps_the_offer(store):
    profile = add_profile(store._engine, "Backend")
    other = add_profile(store._engine, "Data")
    offer = make_offer(status="applied", status_changed_at=NOW)
    store.add(offer)
    store.add_evaluation(make_evaluation(offer.id, profile.id))
    store.add_evaluation(make_evaluation(offer.id, other.id, notices=("Kept",)))

    with store._engine.begin() as connection:
        connection.execute(text("DELETE FROM search_profiles WHERE id = :id"), {"id": profile.id})

    assert store.load(offer.id) == offer
    assert [item.id for item in store.list_for_profile(other.id, today=NOW.date())] == [offer.id]
    assert count_rows(store._engine, "evaluations") == 1
    assert count_rows(store._engine, "offer_sources") == 1


def test_a_new_offer_closed_yesterday_leaves_the_list_and_the_day_itself_does_not(store):
    profile = add_profile(store._engine, "Backend")
    closes_today = make_offer(title="Closes today", closes_on=NOW.date(), added_at=NOW)
    closed_yesterday = make_offer(
        title="Closed yesterday", closes_on=date(2026, 12, 31), added_at=NOW
    )
    without_date = make_offer(title="No date", closes_on=None, added_at=NOW)
    marked = make_offer(
        title="Marked",
        status="dismissed",
        status_changed_at=NOW,
        closes_on=date(2026, 12, 31),
        added_at=NOW,
    )
    for offer in (closes_today, closed_yesterday, without_date, marked):
        store.add(offer)
        store.add_evaluation(make_evaluation(offer.id, profile.id))

    on_the_day = {item.id for item in store.list_for_profile(profile.id, today=NOW.date())}
    the_day_after = {item.id for item in store.list_for_profile(profile.id, today=date(2027, 1, 2))}

    assert on_the_day == {closes_today.id, without_date.id, marked.id}
    assert the_day_after == {without_date.id, marked.id}
    assert store.load(closed_yesterday.id).status == "new"
