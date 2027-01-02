"""The constraints of `search_runs` and the repository, with the test database."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from offer_data import add_profile
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from job_helper.domain.search.run import SearchCounts, SearchRun, SourceProgress
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore
from job_helper.infrastructure.database.search_runs import PostgresSearchRunStore
from job_helper.shared.errors import (
    DatabaseRejectedDataError,
    SearchAlreadyRunningError,
    SearchProfileNotFoundError,
)

STARTED = datetime(2027, 1, 1, 9, tzinfo=UTC)
FINISHED = STARTED + timedelta(minutes=5)


def _run(
    profile_id, *, status: str = "running", finished_at=None, counts: SearchCounts | None = None
) -> SearchRun:
    return SearchRun(
        id=uuid4(),
        profile_id=profile_id,
        profile_version=1,
        status=status,  # type: ignore[arg-type]
        started_at=STARTED,
        finished_at=finished_at,
        sources=(SourceProgress("jobicy"), SourceProgress("himalayas")),
        counts=counts or SearchCounts(),
    )


def _insert_raw(engine: Engine, profile_id, **columns) -> None:
    values = {
        "id": uuid4(),
        "profile_id": profile_id,
        "profile_version": 1,
        "status": "running",
        "started_at": STARTED,
        "finished_at": None,
        "sources": "[]",
        "new_count": 0,
        "already_listed_count": 0,
        "excluded_by_title_count": 0,
        "excluded_by_rules_count": 0,
        **columns,
    }
    names = ", ".join(values)
    placeholders = ", ".join(f":{name}" for name in values)
    with engine.begin() as connection:
        connection.execute(
            text(f"INSERT INTO search_runs ({names}) VALUES ({placeholders})"),
            values,
        )


def test_a_second_running_search_is_refused(empty_database: Engine) -> None:
    profile = add_profile(empty_database)
    store = PostgresSearchRunStore(empty_database)
    store.add(_run(profile.id))
    with pytest.raises(SearchAlreadyRunningError):
        store.add(_run(profile.id))


def test_a_search_of_an_unknown_profile_is_refused(empty_database: Engine) -> None:
    with pytest.raises(SearchProfileNotFoundError):
        PostgresSearchRunStore(empty_database).add(_run(uuid4()))


def test_a_finished_search_does_not_block_a_new_one(empty_database: Engine) -> None:
    profile = add_profile(empty_database)
    store = PostgresSearchRunStore(empty_database)
    first = _run(profile.id)
    store.add(first)
    store.save_progress(
        SearchRun(**{**first.__dict__, "status": "completed", "finished_at": FINISHED})
    )
    store.add(_run(profile.id))


@pytest.mark.parametrize(
    "columns",
    [
        {"status": "paused"},
        {"status": "completed"},
        {"finished_at": FINISHED},
        {"sources": '{"not": "an array"}'},
        {"new_count": -1},
        {"excluded_by_rules_count": -1},
    ],
    ids=[
        "unknown_status",
        "finished_missing",
        "running_with_end",
        "sources_not_array",
        "negative_new",
        "negative_rules",
    ],
)
def test_the_table_rejects_a_row_that_breaks_a_constraint(
    empty_database: Engine, columns: dict
) -> None:
    profile = add_profile(empty_database)
    with pytest.raises(IntegrityError):
        _insert_raw(empty_database, profile.id, **columns)


def test_the_store_turns_a_rejected_row_into_a_data_error(empty_database: Engine) -> None:
    profile = add_profile(empty_database)
    store = PostgresSearchRunStore(empty_database)
    bad = _run(profile.id, status="completed", finished_at=None)
    with pytest.raises(DatabaseRejectedDataError):
        store.add(bad)


def test_interrupt_running_ends_a_cut_off_search_and_frees_the_slot(empty_database: Engine) -> None:
    profile = add_profile(empty_database)
    store = PostgresSearchRunStore(empty_database)
    store.add(_run(profile.id))
    store.interrupt_running(FINISHED)
    cut = store.load_last(profile.id)
    assert cut is not None
    assert (cut.status, cut.finished_at) == ("interrupted", FINISHED)
    store.add(_run(profile.id))


def test_save_progress_does_nothing_once_the_search_is_no_longer_running(
    empty_database: Engine,
) -> None:
    profile = add_profile(empty_database)
    store = PostgresSearchRunStore(empty_database)
    run = _run(profile.id)
    store.add(run)
    store.interrupt_running(FINISHED)
    assert store.save_progress(run) is False


def test_counts_and_progress_round_trip(empty_database: Engine) -> None:
    profile = add_profile(empty_database)
    store = PostgresSearchRunStore(empty_database)
    run = _run(
        profile.id,
        counts=SearchCounts(new=2, already_listed=1, excluded_by_title=3, excluded_by_rules=4),
    )
    store.add(run)
    loaded = store.load(run.id)
    assert loaded is not None
    assert loaded.counts == SearchCounts(2, 1, 3, 4)
    assert loaded.started_at == STARTED
    assert [source.source for source in loaded.sources] == ["jobicy", "himalayas"]


def test_deleting_the_profile_deletes_its_searches(empty_database: Engine) -> None:
    profile = add_profile(empty_database)
    PostgresSearchRunStore(empty_database).add(_run(profile.id))
    assert PostgresSearchProfileStore(empty_database).delete(profile.id, expected_version=1)
    with empty_database.connect() as connection:
        count = connection.execute(text("SELECT count(*) FROM search_runs")).scalar_one()
    assert count == 0
