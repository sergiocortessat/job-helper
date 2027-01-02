"""The three cases of searching again, and the exact minute that ends the wait."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from job_helper.domain.search.repeat import plan_sources
from job_helper.domain.search.run import (
    COUNTRY_SOURCES,
    SEARCH_SOURCES,
    SearchRun,
    SourceProgress,
)
from job_helper.shared.errors import SearchTooSoonError

FINISHED = datetime(2027, 1, 1, 10, 0, 0, 500_000, tzinfo=UTC)
AVAILABLE = datetime(2027, 1, 1, 11, 0, 0, tzinfo=UTC)


def _run(
    *,
    status: str = "completed",
    profile_version: int = 1,
    failed: tuple[str, ...] = (),
) -> SearchRun:
    sources = tuple(
        SourceProgress(source, state="failed" if source in failed else "done", failure=None)
        for source in SEARCH_SOURCES
    )
    return SearchRun(
        id=uuid4(),
        profile_id=uuid4(),
        profile_version=profile_version,
        status=status,  # type: ignore[arg-type]
        started_at=FINISHED - timedelta(minutes=5),
        finished_at=FINISHED if status != "running" else None,
        sources=sources,
    )


def sources_to_ask(last: SearchRun | None, profile_version: int, now: datetime) -> tuple[str, ...]:
    """The names of the sources that a new search asks."""
    planned = plan_sources(last, profile_version, (), {}, now)
    return tuple(progress.source for progress in planned if progress.state == "pending")


def test_without_a_last_search_every_source_is_asked() -> None:
    assert sources_to_ask(None, 1, FINISHED) == SEARCH_SOURCES


@pytest.mark.parametrize("status", ["interrupted", "failed"])
def test_a_search_that_did_not_complete_does_not_wait(status: str) -> None:
    # RF-10: the sources cut by the search are not done, so they are asked at once.
    cut = _run(status=status, failed=SEARCH_SOURCES)
    assert sources_to_ask(cut, 1, FINISHED) == SEARCH_SOURCES


def test_a_changed_profile_does_not_wait() -> None:
    assert sources_to_ask(_run(profile_version=1), 2, FINISHED) == SEARCH_SOURCES


def test_inside_the_hour_with_no_failed_source_the_search_is_too_soon() -> None:
    with pytest.raises(SearchTooSoonError) as error:
        sources_to_ask(_run(), 1, AVAILABLE - timedelta(microseconds=1))
    assert error.value.available_at == AVAILABLE


def test_the_minute_of_availability_is_the_whole_second_after_an_hour() -> None:
    # 10:00:00.500 plus one hour is shown as 11:00:00, the whole second.
    with pytest.raises(SearchTooSoonError) as error:
        sources_to_ask(_run(), 1, AVAILABLE - timedelta(seconds=1))
    assert error.value.available_at.replace(microsecond=0) == AVAILABLE
    assert error.value.available_at.microsecond == 0


def test_at_the_available_second_every_source_is_asked_again() -> None:
    assert sources_to_ask(_run(), 1, AVAILABLE) == SEARCH_SOURCES


def test_inside_the_hour_only_the_failed_source_is_asked() -> None:
    last = _run(failed=("himalayas",))
    assert sources_to_ask(last, 1, AVAILABLE - timedelta(minutes=1)) == ("himalayas",)


def test_both_failed_inside_the_hour_asks_both_in_order() -> None:
    last = _run(failed=SEARCH_SOURCES)
    assert sources_to_ask(last, 1, AVAILABLE - timedelta(minutes=1)) == SEARCH_SOURCES


def _progress(last: SearchRun, source: str) -> SourceProgress:
    return next(item for item in last.sources if item.source == source)


def _cut(
    *,
    since: datetime | None,
    done_steps: tuple[str, ...] = (),
    state: str = "failed",
    done_at: datetime | None = None,
) -> SearchRun:
    """A search where every source was cut, each with its own steps and start."""
    sources = tuple(
        SourceProgress(
            source,
            state=state,  # type: ignore[arg-type]
            countries_done=len(done_steps) if source in COUNTRY_SOURCES else 0,
            countries_total=2 if source in COUNTRY_SOURCES else 0,
            done_steps=done_steps,
            since=since,
            done_at=done_at,
        )
        for source in SEARCH_SOURCES
    )
    return SearchRun(
        id=uuid4(),
        profile_id=uuid4(),
        profile_version=1,
        status="interrupted",
        started_at=FINISHED - timedelta(minutes=5),
        finished_at=FINISHED,
        sources=sources,
    )


def _planned(last: SearchRun | None, *, now: datetime = FINISHED, waits=None, version=1):
    return plan_sources(last, version, ("ES", "PT"), waits or {}, now)


def test_a_reading_started_less_than_a_day_ago_asks_only_the_missing_steps() -> None:
    last = _cut(since=FINISHED - timedelta(hours=2), done_steps=("ES",))

    planned = _planned(last)

    assert all(item.state == "pending" for item in planned)
    assert all(item.done_steps == ("ES",) for item in planned)
    assert all(item.countries_done == 1 for item in planned if item.source == "himalayas")


def test_a_reading_started_a_day_ago_or_more_asks_from_the_start() -> None:
    last = _cut(since=FINISHED - timedelta(hours=24), done_steps=("ES",))

    planned = _planned(last)

    assert all(item.done_steps == () for item in planned)
    assert all(item.countries_done == 0 for item in planned)


def test_a_done_source_is_asked_again_only_from_one_hour_after_it_finished() -> None:
    done_at = FINISHED - timedelta(minutes=59)
    last = _cut(since=None, state="done", done_at=done_at)

    with pytest.raises(SearchTooSoonError) as too_soon:
        _planned(last, now=FINISHED)
    assert too_soon.value.available_at == (done_at + timedelta(hours=1)).replace(microsecond=0)

    planned = _planned(last, now=done_at + timedelta(hours=1))
    assert all(item.state == "pending" for item in planned)


def test_a_source_with_a_wait_is_kept_out_with_its_retry_time() -> None:
    retry = FINISHED + timedelta(minutes=5)
    last = _cut(since=FINISHED - timedelta(minutes=10), done_steps=("ES",))

    planned = _planned(last, waits={"himalayas": retry})

    himalayas = next(item for item in planned if item.source == "himalayas")
    assert himalayas.state == "failed"
    assert himalayas.failure == "rate_limited"
    assert himalayas.retry_at == retry
    assert himalayas.countries_done == 1


def test_nothing_waits_without_a_limit() -> None:
    # Nothing is pending and the time to ask again is the first wait to pass.
    waits = {
        source: FINISHED + timedelta(minutes=minutes)
        for source, minutes in zip(SEARCH_SOURCES, (7, 3, 9), strict=False)
    }
    last = _cut(since=FINISHED - timedelta(minutes=5))

    with pytest.raises(SearchTooSoonError) as too_soon:
        _planned(last, waits=waits)

    assert too_soon.value.available_at == FINISHED + timedelta(minutes=3)


def test_a_wait_that_has_passed_is_ignored() -> None:
    last = _cut(since=None)

    planned = _planned(last, waits={"jobicy": FINISHED - timedelta(seconds=1)})

    assert all(item.state == "pending" for item in planned)


def test_an_edited_profile_does_not_keep_the_steps_of_the_last_search() -> None:
    last = _cut(since=FINISHED - timedelta(hours=2), done_steps=("ES",))

    planned = _planned(last, version=2)

    assert all(item.done_steps == () for item in planned)
