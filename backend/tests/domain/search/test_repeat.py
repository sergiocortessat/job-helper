"""The three cases of searching again, and the exact minute that ends the wait."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from job_helper.domain.search.repeat import sources_to_ask
from job_helper.domain.search.run import SEARCH_SOURCES, SearchRun, SourceProgress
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


def test_without_a_last_search_every_source_is_asked() -> None:
    assert sources_to_ask(None, 1, FINISHED) == SEARCH_SOURCES


@pytest.mark.parametrize("status", ["interrupted", "failed"])
def test_a_search_that_did_not_complete_does_not_wait(status: str) -> None:
    assert sources_to_ask(_run(status=status), 1, FINISHED) == SEARCH_SOURCES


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
