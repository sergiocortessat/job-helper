"""Says whether a profile can be searched again, and with which sources."""

from datetime import datetime, timedelta

from job_helper.domain.search.run import SEARCH_SOURCES, SearchRun
from job_helper.shared.errors import SearchTooSoonError

_WAIT = timedelta(hours=1)


def sources_to_ask(last: SearchRun | None, profile_version: int, now: datetime) -> tuple[str, ...]:
    """The sources of a new search, given the last search of the profile.

    Less than one hour after a completed search of the same profile version, only the
    sources that failed are asked. If none did, raise `SearchTooSoonError`.
    """
    if last is None or last.status != "completed" or last.profile_version != profile_version:
        return SEARCH_SOURCES
    # Whole seconds: this is the time the person is told.
    available_at = (last.finished_at + _WAIT).replace(microsecond=0)
    if now >= available_at:
        return SEARCH_SOURCES
    failed = {progress.source for progress in last.sources if progress.state == "failed"}
    if not failed:
        raise SearchTooSoonError(available_at)
    return tuple(source for source in SEARCH_SOURCES if source in failed)
