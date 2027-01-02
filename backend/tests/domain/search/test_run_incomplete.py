"""When a search answer says it is incomplete (RF-14). Fictional progress, no database."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from job_helper.domain.search.run import SearchRun, SourceProgress

STARTED = datetime(2027, 1, 1, 9, tzinfo=UTC)


def _run(status: str, *states: str) -> SearchRun:
    sources = tuple(SourceProgress(f"source{n}", state=state) for n, state in enumerate(states))
    return SearchRun(
        id=uuid4(),
        profile_id=uuid4(),
        profile_version=1,
        status=status,  # type: ignore[arg-type]
        started_at=STARTED,
        finished_at=None if status == "running" else STARTED + timedelta(minutes=3),
        sources=sources,
    )


def test_a_running_search_is_not_incomplete_yet() -> None:
    assert _run("running", "running", "pending").incomplete is False


def test_a_completed_search_with_every_source_done_is_complete() -> None:
    assert _run("completed", "done", "done").incomplete is False


@pytest.mark.parametrize(
    ("status", "states"),
    [
        ("completed", ("done", "failed")),
        ("interrupted", ("done", "done")),
        ("failed", ("done", "done")),
    ],
)
def test_a_search_that_did_not_complete_or_has_a_source_not_done_is_incomplete(status, states):
    assert _run(status, *states).incomplete is True
