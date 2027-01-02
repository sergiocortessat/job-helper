"""Use case: start a search of a search profile."""

from collections.abc import Callable, Mapping
from datetime import datetime
from functools import partial
from uuid import UUID

from job_helper.application.ports import (
    OfferFetcher,
    OfferStore,
    SearchProfileStore,
    SearchRunner,
    SearchRunStore,
    SearchWork,
)
from job_helper.application.search.run_search import run_search
from job_helper.application.search.search_content import SearchContent, to_search_content
from job_helper.domain.search.country_order import country_order
from job_helper.domain.search.repeat import plan_sources
from job_helper.domain.search.run import SearchRun
from job_helper.shared.errors import SearchProfileNotFoundError


def start_search(
    profiles: SearchProfileStore,
    runs: SearchRunStore,
    offers: OfferStore,
    fetchers: Mapping[str, OfferFetcher],
    runner: SearchRunner,
    *,
    profile_id: UUID,
    new_id: Callable[[], UUID],
    now: Callable[[], datetime],
) -> SearchContent:
    """Save a new search, leave it running in the background and return it.

    It uses the profile as it is saved now. Raise `SearchProfileNotFoundError`,
    `SearchAlreadyRunningError` or `SearchTooSoonError`.
    """
    profile = profiles.load(profile_id)
    if profile is None:
        raise SearchProfileNotFoundError()
    run: SearchRun | None = None

    def prepare() -> SearchWork:
        nonlocal run
        # The runner has nothing running, so a search still saved as running was cut off.
        runs.interrupt_running(now())
        at = now()
        sources = plan_sources(
            runs.load_last(profile_id),
            profile.version,
            country_order(profile.search_areas),
            runs.load_retry_times(at),
            at,
        )
        run = SearchRun(
            id=new_id(),
            profile_id=profile_id,
            profile_version=profile.version,
            status="running",
            started_at=now(),
            finished_at=None,
            sources=sources,
        )
        runs.add(run)
        return partial(
            run_search, runs, offers, fetchers, run=run, profile=profile, new_id=new_id, now=now
        )

    runner.launch_search(prepare)
    return to_search_content(run)
