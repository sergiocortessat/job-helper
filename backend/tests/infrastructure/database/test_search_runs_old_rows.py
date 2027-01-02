"""Rows of `search_runs` saved before the continued searches: they read with defaults (CB-03).

The row is written with the store, then its progress is cut back to the fields the earlier
version wrote. Fictional profile; the test database only.
"""

import json
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from offer_data import add_profile
from sqlalchemy import Engine, text

from job_helper.domain.search.repeat import plan_sources
from job_helper.domain.search.run import SearchCounts, SearchRun, SourceProgress
from job_helper.infrastructure.database.search_runs import PostgresSearchRunStore

STARTED = datetime(2027, 1, 1, 9, tzinfo=UTC)
FINISHED = STARTED + timedelta(minutes=5)
OLD_FIELDS = (
    "source",
    "state",
    "failure",
    "countries_done",
    "countries_total",
    "more_left",
    "unknown_places",
    "skipped",
)


def _old_row(engine: Engine, profile_id) -> UUID:
    """A finished search whose Himalayas source failed, saved the way the earlier version did."""
    run_id = uuid4()
    run = SearchRun(
        id=run_id,
        profile_id=profile_id,
        profile_version=1,
        status="completed",
        started_at=STARTED,
        finished_at=FINISHED,
        sources=(
            SourceProgress("jobicy", state="done", countries_done=0, countries_total=0),
            SourceProgress(
                "himalayas",
                state="failed",
                failure="no_answer",
                countries_done=2,
                countries_total=3,
                done_steps=("PT",),
                since=STARTED,
            ),
        ),
        counts=SearchCounts(),
    )
    PostgresSearchRunStore(engine).add(run)
    old_sources = []
    for source in (
        {
            "source": "jobicy",
            "state": "done",
            "failure": None,
            "countries_done": 0,
            "countries_total": 0,
            "more_left": False,
            "unknown_places": 0,
            "skipped": 0,
        },
        {
            "source": "himalayas",
            "state": "failed",
            "failure": "no_answer",
            "countries_done": 2,
            "countries_total": 3,
            "more_left": False,
            "unknown_places": 0,
            "skipped": 0,
        },
    ):
        old_sources.append({key: value for key, value in source.items() if key in OLD_FIELDS})
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE search_runs SET sources = CAST(:sources AS jsonb) WHERE id = :id"),
            {"sources": json.dumps(old_sources), "id": run_id},
        )
    return run_id


def test_an_old_row_reads_with_the_defaults_of_the_new_fields(empty_database):
    profile = add_profile(empty_database, "Backend")
    run_id = _old_row(empty_database, profile.id)

    loaded = PostgresSearchRunStore(empty_database).load(run_id)

    himalayas = loaded.sources[1]
    assert himalayas.done_steps == ()
    assert himalayas.since is None
    assert himalayas.done_at is None
    assert himalayas.retry_at is None
    assert loaded.sources[0].done_at is None


def test_a_failed_himalayas_in_an_old_row_is_asked_for_all_countries(empty_database):
    profile = add_profile(empty_database, "Backend")
    run_id = _old_row(empty_database, profile.id)
    last = PostgresSearchRunStore(empty_database).load(run_id)

    planned = plan_sources(last, 1, ("ES", "PT", "DE"), {}, FINISHED + timedelta(hours=2))

    himalayas = next(item for item in planned if item.source == "himalayas")
    assert himalayas.state == "pending"
    assert himalayas.done_steps == ()
    assert himalayas.countries_done == 0
