"""The reading of the sources of one search, with fake stores and fetchers."""

import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from offer_data import NO_FILTERS, NOW, JobTitle, SearchAreas

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.application.search.run_search import run_search
from job_helper.application.search.search_content import to_search_content
from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.domain.search.run import SearchCounts, SearchRun, SourceProgress
from job_helper.shared.errors import OfferSourceUnavailableError

STARTED = datetime(2027, 1, 1, 9, tzinfo=UTC)
SECRET_TITLE = "Secret role title"


def _profile() -> SearchProfile:
    return SearchProfile(
        id=uuid4(),
        name="Backend",
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=uuid4(),
        work_country="ES",
        job_titles=(JobTitle("Backend developer", ()),),
        filters=NO_FILTERS,
        search_areas=SearchAreas(worldwide=False, regions=("europe",), countries=()),
        looking_for="Remote Python jobs",
    )


def _found(external_id: str, title: str = "Backend developer") -> FoundOffer:
    source = OfferSource(source="jobicy", external_id=external_id, page_url=None, apply_url=None)
    return FoundOffer(
        title=title,
        company=f"Company {external_id}",
        worldwide=False,
        regions=("europe",),
        countries=(),
        workplace="remote",
        description=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        seniority=None,
        contract_type=None,
        posted_on=None,
        closes_on=None,
        source=source,
    )


def _batch(*external_ids: str, done: int = 1, total: int = 2) -> OfferBatch:
    return OfferBatch(
        offers=tuple(_found(external_id) for external_id in external_ids),
        countries_done=done,
        countries_total=total,
    )


class FakeRuns:
    """Keeps the searches in memory and records each saved progress."""

    def __init__(self) -> None:
        self.runs: dict[UUID, SearchRun] = {}
        self.saved: list[SearchRun] = []

    def add(self, run: SearchRun) -> None:
        self.runs[run.id] = run

    def load(self, search_id: UUID) -> SearchRun | None:
        return self.runs.get(search_id)

    def load_last(self, profile_id: UUID) -> SearchRun | None:
        return None

    def save_progress(self, run: SearchRun) -> bool:
        stored = self.runs.get(run.id)
        if stored is None or stored.status != "running":
            return False
        self.runs[run.id] = run
        self.saved.append(run)
        return True

    def interrupt_running(self, at: datetime) -> None:
        return None


class FakeWriter:
    def __init__(self, store: "FakeOffers") -> None:
        self._store = store

    def lock_profile(self, profile_id: UUID) -> bool:
        return not self._store.profile_deleted

    def find_copy(self, found: object) -> None:
        return None

    def add(self, offer: object) -> None:
        self._store.added.append(offer)

    def save_evaluation(self, evaluation: object) -> None:
        return None

    def save_joined(self, offer: object) -> None:
        return None

    def passed(self, offer_id: UUID, profile_id: UUID) -> bool | None:
        return None

    def load_new_offers(self, profile_id: UUID) -> list[object]:
        return []


class FakeOffers:
    def __init__(self) -> None:
        self.added: list[object] = []
        self.profile_deleted = False

    @contextmanager
    def open_batch(self) -> Iterator[FakeWriter]:
        yield FakeWriter(self)


class FakeFetcher:
    """Gives its batches in order; an item that is an exception is raised instead."""

    def __init__(self, *items: object, on_batch: Callable[[], None] | None = None) -> None:
        self._items = items
        self._on_batch = on_batch
        self.calls = 0

    def fetch(
        self, job_titles: object, areas: object, done_steps: object = ()
    ) -> Iterator[OfferBatch]:
        self.calls += 1
        for item in self._items:
            if isinstance(item, BaseException):
                raise item
            yield item
            if self._on_batch is not None:
                self._on_batch()


def _run(profile: SearchProfile, runs: FakeRuns) -> SearchRun:
    run = SearchRun(
        id=uuid4(),
        profile_id=profile.id,
        profile_version=profile.version,
        status="running",
        started_at=STARTED,
        finished_at=None,
        sources=(SourceProgress("jobicy"), SourceProgress("himalayas")),
    )
    runs.add(run)
    return run


def _read(runs, offers, fetchers, run, profile, should_stop=lambda: False) -> SearchRun:
    run_search(
        runs,
        offers,
        fetchers,
        should_stop,
        run=run,
        profile=profile,
        new_id=uuid4,
        now=lambda: STARTED,
    )
    return runs.runs[run.id]


def test_both_sources_read_the_search_completes_with_counts() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {
        "jobicy": FakeFetcher(_batch("a", "b", done=2, total=2)),
        "himalayas": FakeFetcher(_batch("c", done=1, total=1)),
    }
    done = _read(runs, offers, fetchers, run, profile)
    assert done.status == "completed"
    assert done.finished_at == STARTED
    assert [source.state for source in done.sources] == ["done", "done"]
    assert done.counts.new == 3
    assert done.counts.read == 3


def test_progress_is_saved_after_each_batch_while_the_search_runs() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {
        "jobicy": FakeFetcher(_batch("a", done=1, total=2), _batch("b", done=2, total=2)),
        "himalayas": FakeFetcher(),
    }
    _read(runs, offers, fetchers, run, profile)
    running = [saved for saved in runs.saved if saved.status == "running"]
    assert [saved.counts.new for saved in running][:3] == [0, 1, 2]
    assert running[0].sources[0].state == "running"


def test_a_source_that_fails_midway_is_failed_and_the_other_still_runs() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {
        "jobicy": FakeFetcher(
            _batch("a", done=1, total=2), OfferSourceUnavailableError("jobicy", "rate_limited")
        ),
        "himalayas": FakeFetcher(_batch("c")),
    }
    done = _read(runs, offers, fetchers, run, profile)
    jobicy, himalayas = done.sources
    assert (jobicy.state, jobicy.failure) == ("failed", "rate_limited")
    assert himalayas.state == "done"
    assert done.status == "completed"
    assert done.counts.new == 2


def test_both_sources_failing_completes_with_both_failed() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {
        "jobicy": FakeFetcher(OfferSourceUnavailableError("jobicy", "no_answer")),
        "himalayas": FakeFetcher(OfferSourceUnavailableError("himalayas", "bad_answer")),
    }
    done = _read(runs, offers, fetchers, run, profile)
    assert done.status == "completed"
    assert [(source.state, source.failure) for source in done.sources] == [
        ("failed", "no_answer"),
        ("failed", "bad_answer"),
    ]


def test_an_unexpected_error_ends_the_search_as_failed_without_the_text_of_the_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {
        "jobicy": FakeFetcher(RuntimeError(f"unexpected {SECRET_TITLE}")),
        "himalayas": FakeFetcher(),
    }
    with caplog.at_level(logging.ERROR):
        done = _read(runs, offers, fetchers, run, profile)
    assert done.status == "failed"
    assert done.finished_at == STARTED
    assert SECRET_TITLE not in caplog.text
    assert "RuntimeError" in caplog.text


def test_a_stop_between_two_requests_ends_the_search_as_interrupted() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {
        "jobicy": FakeFetcher(_batch("a", done=1, total=2), _batch("b", done=2, total=2)),
        "himalayas": FakeFetcher(_batch("c")),
    }
    answers = iter([False, True])
    done = _read(runs, offers, fetchers, run, profile, should_stop=lambda: next(answers, True))
    assert done.status == "interrupted"
    assert done.sources[1].state == "pending"
    assert fetchers["himalayas"].calls == 0


def test_a_stop_before_the_first_request_sends_no_request() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetchers = {"jobicy": FakeFetcher(_batch("a")), "himalayas": FakeFetcher()}
    done = _read(runs, offers, fetchers, run, profile, should_stop=lambda: True)
    assert done.status == "interrupted"
    assert fetchers["jobicy"].calls == 0


def test_a_profile_deleted_midway_saves_nothing_more() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    offers.profile_deleted = True
    fetchers = {"jobicy": FakeFetcher(_batch("a")), "himalayas": FakeFetcher()}
    _read(runs, offers, fetchers, run, profile)
    assert offers.added == []


def test_a_title_the_profile_does_not_match_is_counted_and_not_saved() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    off_title = OfferBatch(offers=(_found("z", title="Kitchen porter"),), countries_total=1)
    fetchers = {"jobicy": FakeFetcher(off_title), "himalayas": FakeFetcher()}
    done = _read(runs, offers, fetchers, run, profile)
    assert offers.added == []
    assert done.counts == SearchCounts(excluded_by_title=1)


def test_a_search_that_is_no_longer_running_is_not_saved_again() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    runs.runs[run.id] = replace(run, status="interrupted", finished_at=STARTED)
    fetchers = {"jobicy": FakeFetcher(_batch("a")), "himalayas": FakeFetcher()}
    _read(runs, offers, fetchers, run, profile)
    assert runs.saved == []


def test_an_offer_closing_today_is_new_and_one_closed_yesterday_is_excluded_by_rules() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    closing_today = replace(_found("a"), closes_on=date(2027, 1, 1))
    closed_yesterday = replace(_found("b"), closes_on=date(2026, 12, 31))
    fetchers = {
        "jobicy": FakeFetcher(
            OfferBatch(offers=(closing_today, closed_yesterday), countries_total=1)
        ),
        "himalayas": FakeFetcher(),
    }
    done = _read(runs, offers, fetchers, run, profile)
    assert (done.counts.new, done.counts.excluded_by_rules, done.counts.read) == (1, 1, 2)


def test_the_same_title_and_company_left_out_in_two_sources_counts_once() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    in_jobicy = replace(_found("a", title="Kitchen porter"), company="Example Labs")
    in_himalayas = replace(
        _found("b", title="Kitchen porter"),
        company="Example Labs",
        source=OfferSource(source="himalayas", external_id="b", page_url=None, apply_url=None),
    )
    fetchers = {
        "jobicy": FakeFetcher(OfferBatch(offers=(in_jobicy,), countries_total=1)),
        "himalayas": FakeFetcher(OfferBatch(offers=(in_himalayas,), countries_total=1)),
    }
    done = _read(runs, offers, fetchers, run, profile)
    assert done.counts.excluded_by_title == 1
    assert offers.added == []


def test_a_country_counts_only_once_its_offers_are_saved() -> None:
    # RF-09 and RF-11: the step ends after its offers; the country is done only then.
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    fetcher = FakeFetcher(
        OfferBatch(offers=(_found("a"),), countries_done=0, countries_total=1),
        OfferBatch(offers=(), countries_done=1, countries_total=1, finished_step="ES"),
    )

    _read(runs, offers, {"jobicy": fetcher, "himalayas": FakeFetcher()}, run, profile)

    # The saves: the start, after the offers of the first batch, after the step's end, the end.
    after_offers, after_step = runs.saved[1].sources[0], runs.saved[2].sources[0]
    assert (after_offers.countries_done, after_offers.done_steps) == (0, ())
    assert (after_step.countries_done, after_step.done_steps) == (1, ("ES",))


def test_a_limit_keeps_its_retry_time_and_the_source_fails() -> None:
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    retry_at = STARTED.replace(hour=10)
    limit = OfferSourceUnavailableError("himalayas", "rate_limited", retry_at)
    fetchers = {"jobicy": FakeFetcher(), "himalayas": FakeFetcher(_batch("c"), limit)}

    done = _read(runs, offers, fetchers, run, profile)

    himalayas = done.sources[1]
    assert (himalayas.state, himalayas.failure, himalayas.retry_at) == (
        "failed",
        "rate_limited",
        retry_at,
    )
    assert done.incomplete is True


def test_a_source_with_offers_left_ends_done_and_only_warns() -> None:
    # RF-14: reaching the page limit ends the source as `done`; `offers_left_unread` is a warning.
    runs, offers, profile = FakeRuns(), FakeOffers(), _profile()
    run = _run(profile, runs)
    left = OfferBatch(offers=(_found("a"),), countries_done=0, countries_total=0, more_left=True)
    fetchers = {"jobicy": FakeFetcher(left), "himalayas": FakeFetcher()}

    done = _read(runs, offers, fetchers, run, profile)
    content = to_search_content(done)

    assert done.sources[0].state == "done"
    assert done.incomplete is False
    assert content.incomplete is False
    assert ("jobicy", "offers_left_unread") in [
        (warning.source, warning.code) for warning in content.warnings
    ]
