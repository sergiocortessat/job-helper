"""Use case: read the sources of a search and save what they give."""

import logging
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.application.ports import OfferFetcher, OfferStore, SearchRunStore
from job_helper.application.search.recheck_offers import recheck_offers
from job_helper.application.search.save_found_offers import save_found_offers
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.domain.search.run import RunStatus, SearchRun, SourceProgress
from job_helper.domain.search.tally import Tally
from job_helper.shared.errors import OfferSourceUnavailableError

_log = logging.getLogger(__name__)


def run_search(
    runs: SearchRunStore,
    offers: OfferStore,
    fetchers: Mapping[str, OfferFetcher],
    should_stop: Callable[[], bool],
    *,
    run: SearchRun,
    profile: SearchProfile,
    new_id: Callable[[], UUID],
    now: Callable[[], datetime],
) -> None:
    """Run a saved search to its end. It raises nothing: a failure ends it as `failed`."""
    try:
        recheck_offers(offers, profile, today=now().date())
        stopped = _read_sources(
            runs, offers, fetchers, should_stop, run=run, profile=profile, new_id=new_id, now=now
        )
        _finish(runs, run.id, "interrupted" if stopped else "completed", now())
    except Exception as error:
        # Only the type: the text of an error can repeat a title or a search term.
        _log.error("The search failed: %s", type(error).__name__)
        try:
            _finish(runs, run.id, "failed", now())
        except Exception as second_error:
            _log.error("The failed search was not saved: %s", type(second_error).__name__)


def _read_sources(
    runs: SearchRunStore,
    offers: OfferStore,
    fetchers: Mapping[str, OfferFetcher],
    should_stop: Callable[[], bool],
    *,
    run: SearchRun,
    profile: SearchProfile,
    new_id: Callable[[], UUID],
    now: Callable[[], datetime],
) -> bool:
    """Read each pending source, saving the progress as it goes. Say if it was asked to stop.

    It also ends when the profile was deleted, and then there is nothing left to save.
    """
    tally = Tally()
    for index, asked in enumerate(run.sources):
        # The others are not asked this time.
        if asked.state != "pending":
            continue
        if should_stop():
            return True
        since = asked.since or _this_second(now)
        run = _with_source(run, index, replace(asked, state="running", since=since))
        if not runs.save_progress(run):
            return False
        try:
            # The next request is sent only when the next batch is asked for.
            fetcher = fetchers[asked.source]
            batches = fetcher.fetch(profile.job_titles, profile.search_areas, asked.done_steps)
            for batch in batches:
                if not save_found_offers(
                    offers, profile, batch.offers, tally=tally, new_id=new_id, now=now
                ):
                    return False
                progress = _add_batch(run.sources[index], batch)
                run = replace(_with_source(run, index, progress), counts=tally.counts())
                if not runs.save_progress(run):
                    return False
                if should_stop():
                    return True
        except OfferSourceUnavailableError as error:
            progress = replace(
                run.sources[index], state="failed", failure=error.reason, retry_at=error.retry_at
            )
        else:
            total = run.sources[index].countries_total
            progress = replace(
                run.sources[index], state="done", countries_done=total, done_at=_this_second(now)
            )
        run = _with_source(run, index, progress)
        if not runs.save_progress(run):
            return False
    return False


def _add_batch(progress: SourceProgress, batch: OfferBatch) -> SourceProgress:
    """The progress after the offers of the batch are saved."""
    done_steps = progress.done_steps
    if batch.finished_step is not None:
        done_steps = (*done_steps, batch.finished_step)
    return replace(
        progress,
        countries_done=batch.countries_done,
        countries_total=batch.countries_total,
        more_left=progress.more_left or batch.more_left,
        unknown_places=progress.unknown_places + len(batch.unknown_places),
        skipped=progress.skipped + batch.skipped,
        done_steps=done_steps,
    )


def _this_second(now: Callable[[], datetime]) -> datetime:
    return now().replace(microsecond=0)


def _with_source(run: SearchRun, index: int, progress: SourceProgress) -> SearchRun:
    sources = (*run.sources[:index], progress, *run.sources[index + 1 :])
    return replace(run, sources=sources)


def _finish(runs: SearchRunStore, search_id: UUID, status: RunStatus, at: datetime) -> None:
    """End the search with the progress that was saved last, if it still exists."""
    run = runs.load(search_id)
    if run is not None:
        runs.save_progress(replace(run, status=status, finished_at=at))
