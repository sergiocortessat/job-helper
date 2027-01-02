"""Says what a new search of a profile asks of each source."""

from collections.abc import Mapping
from dataclasses import replace
from datetime import datetime, timedelta

from job_helper.domain.search.run import (
    COUNTRY_SOURCES,
    SEARCH_SOURCES,
    SearchRun,
    SourceProgress,
)
from job_helper.shared.errors import SearchTooSoonError

# A source that was read to its end is not asked again for this long.
_WAIT_AFTER_DONE = timedelta(hours=1)
# A reading that did not end goes on where it stopped for this long after it started.
_READING_LIFE = timedelta(hours=24)


def plan_sources(
    last: SearchRun | None,
    profile_version: int,
    countries: tuple[str, ...],
    waits: Mapping[str, datetime],
    now: datetime,
) -> tuple[SourceProgress, ...]:
    """The sources of a new search, given the last search of the profile.

    `countries` are the ones of the profile, in the order in which they are asked. `waits`
    says until when each source asked not to be asked, whatever the profile.

    A source to ask is `pending`. One read less than an hour ago stays `done`, and one that
    has to wait is `failed`. If none is `pending`, raise `SearchTooSoonError`.
    """
    # A changed profile starts from the start.
    usable = last is not None and last.profile_version == profile_version
    planned: list[SourceProgress] = []
    available_at: list[datetime] = []
    for source in SEARCH_SOURCES:
        before = None
        if usable:
            before = next((item for item in last.sources if item.source == source), None)
        wait = waits.get(source)
        if wait is not None and wait <= now:
            wait = None

        if before is not None and before.state == "done":
            # A search saved before this date was kept says only when it ended.
            done_at = before.done_at or last.finished_at
            # Whole seconds: this is the time the person is told.
            again_at = (done_at + _WAIT_AFTER_DONE).replace(microsecond=0)
            if now < again_at:
                planned.append(_keep_done(before, done_at))
                available_at.append(again_at if wait is None else max(again_at, wait))
                continue

        if wait is None:
            planned.append(_to_ask(source, before, countries, now))
        else:
            planned.append(_keep_out(source, before, countries, wait, now))
            available_at.append(wait)

    if all(progress.state != "pending" for progress in planned):
        raise SearchTooSoonError(min(available_at))
    return tuple(planned)


def _goes_on(before: SourceProgress | None, now: datetime) -> bool:
    """Say whether the next reading of the source goes on where this one stopped."""
    if before is None or before.state == "done" or before.since is None:
        return False
    return now - before.since < _READING_LIFE


def _keep_done(before: SourceProgress, done_at: datetime) -> SourceProgress:
    """Its countries stay. The other numbers count only what a search reads."""
    return replace(
        before, done_at=done_at, more_left=False, unknown_places=0, skipped=0, retry_at=None
    )


def _to_ask(
    source: str, before: SourceProgress | None, countries: tuple[str, ...], now: datetime
) -> SourceProgress:
    if not _goes_on(before, now):
        return SourceProgress(source)
    return SourceProgress(
        source,
        countries_done=sum(country in before.done_steps for country in countries),
        countries_total=len(countries) if source in COUNTRY_SOURCES else 0,
        done_steps=before.done_steps,
        since=before.since,
    )


def _keep_out(
    source: str,
    before: SourceProgress | None,
    countries: tuple[str, ...],
    retry_at: datetime,
    now: datetime,
) -> SourceProgress:
    """A source that has to wait, with the countries it had."""
    done, total = 0, len(countries) if source in COUNTRY_SOURCES else 0
    if before is not None and before.countries_total:
        done, total = before.countries_done, before.countries_total
    goes_on = _goes_on(before, now)
    return SourceProgress(
        source,
        state="failed",
        failure="rate_limited",
        countries_done=done,
        countries_total=total,
        done_steps=before.done_steps if goes_on else (),
        since=before.since if goes_on else None,
        retry_at=retry_at,
    )
