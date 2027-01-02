"""The search routes with the real database and fake job sources. The offers are fictional."""

import dataclasses
import logging
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from offer_data import NOW, add_profile, count_rows

from job_helper import bootstrap, main
from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.search.country_order import country_order
from job_helper.domain.search.run import SearchCounts, SearchRun, SourceProgress
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore
from job_helper.infrastructure.database.search_runs import PostgresSearchRunStore
from job_helper.infrastructure.search_thread import SearchThread
from job_helper.presentation.api.app import create_app
from job_helper.shared.errors import OfferSourceUnavailableError

FOREIGN_ORIGIN = "https://elsewhere.example.test"
UNREACHABLE_DATABASE = "postgresql://127.0.0.1:1/job_helper_test"
SECRET_TITLE = "Confidential role title"


class _Runner(SearchThread):
    """The real runner, with a way to wait for its thread to end."""

    def wait_until_idle(self) -> None:
        thread = self._thread
        if thread is not None:
            thread.join(timeout=5)
            assert not thread.is_alive(), "The search did not end."


class _Source:
    """Gives one fictional offer. With `gate`, it waits after saving it until the test says go."""

    def __init__(self, title: str = "Backend developer", gate: bool = False) -> None:
        self.title = title
        self.gate = gate
        self.reached = threading.Event()
        self.proceed = threading.Event()

    def fetch(
        self, job_titles: object, areas: object, done_steps: object = ()
    ) -> Iterator[OfferBatch]:
        external_id = uuid4().hex
        source = OfferSource(
            source="jobicy",
            external_id=external_id,
            page_url=f"https://jobs.example.test/{external_id}",
            apply_url=None,
        )
        found = FoundOffer(
            title=self.title,
            company=f"Company {source.external_id}",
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
        yield OfferBatch(offers=(found,), countries_done=1, countries_total=1)
        if self.gate:
            self.reached.set()
            self.proceed.wait(timeout=5)


@pytest.fixture
def runner() -> Iterator[_Runner]:
    search_runner = _Runner()
    yield search_runner
    search_runner.close()


@pytest.fixture
def make_client(database_url, monkeypatch, api_engines, runner):
    """Each call starts the API again with the given fake sources, as after a restart."""

    def build(jobicy: _Source, himalayas: _Source | None = None) -> TestClient:
        fetchers = {"jobicy": jobicy, "himalayas": himalayas or _Source()}
        services = bootstrap.create_api_services(
            database_url, fetchers=fetchers, search_runner=runner
        )
        app = create_app(services, allowed_origins=main.OWN_ORIGINS, web_origins=(main.WEB_ORIGIN,))
        return TestClient(app, base_url=main.OWN_ORIGINS[0])

    return build


def _error_code(response) -> str:
    return response.json()["error"]["code"]


def test_a_search_answers_at_once_and_finishes_in_the_background(
    empty_database, make_client, runner
) -> None:
    profile = add_profile(empty_database)
    client = make_client(_Source())
    started = client.post(f"/search-profiles/{profile.id}/searches")
    assert started.status_code == 202, started.text
    assert started.json()["status"] == "running"
    runner.wait_until_idle()

    read = client.get(f"/searches/{started.json()['id']}").json()
    assert read["status"] == "completed"
    assert read["counts"]["new"] == 2
    assert [source["state"] for source in read["sources"]] == ["done", "done"]


def test_offers_are_listed_while_the_search_runs(empty_database, make_client, runner) -> None:
    profile = add_profile(empty_database)
    jobicy = _Source(gate=True)
    client = make_client(jobicy)
    started = client.post(f"/search-profiles/{profile.id}/searches").json()
    assert jobicy.reached.wait(timeout=5)

    running = client.get(f"/searches/{started['id']}").json()
    listed = client.get(f"/search-profiles/{profile.id}/offers").json()
    assert running["status"] == "running"
    assert running["counts"]["new"] == 1
    assert len(listed["offers"]) == 1

    jobicy.proceed.set()
    runner.wait_until_idle()
    assert client.get(f"/searches/{started['id']}").json()["status"] == "completed"


def test_a_second_search_while_one_runs_is_a_conflict(empty_database, make_client, runner) -> None:
    profile = add_profile(empty_database)
    jobicy = _Source(gate=True)
    client = make_client(jobicy)
    client.post(f"/search-profiles/{profile.id}/searches")
    assert jobicy.reached.wait(timeout=5)

    second = client.post(f"/search-profiles/{profile.id}/searches")
    assert second.status_code == 409
    assert _error_code(second) == "SEARCH_ALREADY_RUNNING"

    jobicy.proceed.set()
    runner.wait_until_idle()


def test_a_search_again_inside_the_hour_is_too_soon_with_the_minute(
    empty_database, make_client, runner
) -> None:
    profile = add_profile(empty_database)
    client = make_client(_Source())
    client.post(f"/search-profiles/{profile.id}/searches")
    runner.wait_until_idle()

    again = client.post(f"/search-profiles/{profile.id}/searches")
    assert again.status_code == 409
    assert _error_code(again) == "SEARCH_TOO_SOON"
    available = datetime.fromisoformat(again.json()["error"]["details"][0]["message"])
    assert available.microsecond == 0
    assert available - datetime.now(UTC) <= timedelta(hours=1)


def test_a_search_of_an_unknown_profile_is_not_found(empty_database, make_client) -> None:
    client = make_client(_Source())
    response = client.post(f"/search-profiles/{uuid4()}/searches")
    assert response.status_code == 404
    assert _error_code(response) == "SEARCH_PROFILE_NOT_FOUND"


def test_an_unknown_search_is_not_found(empty_database, make_client) -> None:
    client = make_client(_Source())
    response = client.get(f"/searches/{uuid4()}")
    assert response.status_code == 404
    assert _error_code(response) == "SEARCH_NOT_FOUND"


def test_a_search_cut_off_by_a_restart_is_read_as_interrupted(
    empty_database, make_client, database_url
) -> None:
    profile = add_profile(empty_database)
    cut_off = SearchRun(
        id=uuid4(),
        profile_id=profile.id,
        profile_version=profile.version,
        status="running",
        started_at=NOW,
        finished_at=None,
        sources=(SourceProgress("jobicy"), SourceProgress("himalayas")),
    )
    PostgresSearchRunStore(empty_database).add(cut_off)

    client = make_client(_Source())
    response = client.post(f"/search-profiles/{profile.id}/searches")
    assert response.status_code == 202, response.text
    last = client.get(f"/search-profiles/{profile.id}/searches/last").json()
    assert last["id"] != str(cut_off.id)
    previous = PostgresSearchRunStore(empty_database).load(cut_off.id)
    assert previous is not None and previous.status == "interrupted"
    assert previous.counts == SearchCounts()


def test_a_request_from_another_website_is_refused(empty_database, make_client) -> None:
    profile = add_profile(empty_database)
    client = make_client(_Source())
    response = client.post(
        f"/search-profiles/{profile.id}/searches", headers={"Origin": FOREIGN_ORIGIN}
    )
    assert response.status_code == 403
    assert _error_code(response) == "ORIGIN_NOT_ALLOWED"


def test_the_web_app_origin_can_read_a_search(empty_database, make_client) -> None:
    profile = add_profile(empty_database)
    client = make_client(_Source())
    response = client.get(
        f"/search-profiles/{profile.id}/searches/last", headers={"Origin": main.WEB_ORIGIN}
    )
    assert response.status_code == 404
    assert response.headers.get("access-control-allow-origin") == main.WEB_ORIGIN


def test_the_api_starts_without_a_database_and_says_it_did_not_mark_the_searches(
    api_engines, caplog: pytest.LogCaptureFixture
) -> None:
    services = bootstrap.create_api_services(
        UNREACHABLE_DATABASE,
        fetchers={"jobicy": _Source(), "himalayas": _Source()},
        search_runner=SearchThread(),
    )
    app = create_app(services, allowed_origins=main.OWN_ORIGINS, web_origins=(main.WEB_ORIGIN,))
    with caplog.at_level("WARNING"), TestClient(app):
        pass
    assert "not marked" in caplog.text
    assert "DATABASE_UNAVAILABLE" in caplog.text


class _ClosingRunner(SearchThread):
    """Closing the API sets the stop flag, then lets the gated source go: in that order."""

    def __init__(self, release: threading.Event) -> None:
        super().__init__()
        self._release = release

    def close(self) -> None:
        self._stop.set()
        self._release.set()
        super().close()


class _Broken:
    """A source whose unexpected failure repeats the title of an offer."""

    def fetch(
        self, job_titles: object, areas: object, done_steps: object = ()
    ) -> Iterator[OfferBatch]:
        raise RuntimeError(f"unexpected failure for {SECRET_TITLE}")


def _app(database_url: str, fetchers: dict, search_runner: SearchThread):
    services = bootstrap.create_api_services(
        database_url, fetchers=fetchers, search_runner=search_runner
    )
    return create_app(services, allowed_origins=main.OWN_ORIGINS, web_origins=(main.WEB_ORIGIN,))


def test_closing_the_api_stops_the_running_search_and_keeps_what_it_saved(
    empty_database, database_url, api_engines
) -> None:
    profile = add_profile(empty_database)
    jobicy = _Source(gate=True)
    app = _app(
        database_url,
        {"jobicy": jobicy, "himalayas": _Source()},
        _ClosingRunner(jobicy.proceed),
    )
    with TestClient(app, base_url=main.OWN_ORIGINS[0]) as client:
        started = client.post(f"/search-profiles/{profile.id}/searches")
        assert started.status_code == 202, started.text
        assert jobicy.reached.wait(timeout=5)

    stored = PostgresSearchRunStore(empty_database).load(UUID(started.json()["id"]))
    assert stored is not None and stored.status == "interrupted"
    assert [source.state for source in stored.sources] == ["done", "pending"]
    assert count_rows(empty_database, "offers") == 1


def test_a_search_cut_off_while_the_database_was_down_is_marked_when_it_answers_again(
    empty_database, make_client, runner, database_url, api_engines, caplog
) -> None:
    profile = add_profile(empty_database)
    cut_off = SearchRun(
        id=uuid4(),
        profile_id=profile.id,
        profile_version=profile.version,
        status="running",
        started_at=NOW,
        finished_at=None,
        sources=(SourceProgress("jobicy"), SourceProgress("himalayas")),
    )
    PostgresSearchRunStore(empty_database).add(cut_off)
    down = _app(
        UNREACHABLE_DATABASE,
        {"jobicy": _Source(), "himalayas": _Source()},
        SearchThread(),
    )
    with caplog.at_level("WARNING"), TestClient(down):
        pass
    assert "DATABASE_UNAVAILABLE" in caplog.text

    client = make_client(_Source())
    assert client.post(f"/search-profiles/{profile.id}/searches").status_code == 202
    runner.wait_until_idle()

    previous = PostgresSearchRunStore(empty_database).load(cut_off.id)
    assert previous is not None and previous.status == "interrupted"


def test_deleting_the_profile_midway_ends_the_search_without_an_error(
    empty_database, make_client, runner, caplog
) -> None:
    profile = add_profile(empty_database)
    jobicy = _Source(gate=True)
    client = make_client(jobicy)
    started = client.post(f"/search-profiles/{profile.id}/searches").json()
    assert jobicy.reached.wait(timeout=5)

    deleted = client.delete(f"/search-profiles/{profile.id}", params={"version": profile.version})
    assert deleted.status_code == 204, deleted.text
    with caplog.at_level(logging.ERROR):
        jobicy.proceed.set()
        runner.wait_until_idle()

    assert client.get(f"/searches/{started['id']}").status_code == 404
    assert count_rows(empty_database, "offers") == 1
    assert "The search failed" not in caplog.text


def test_an_unexpected_error_ends_the_search_as_failed_and_shows_no_text_of_it(
    empty_database, make_client, runner, caplog
) -> None:
    profile = add_profile(empty_database)
    client = make_client(_Broken())
    with caplog.at_level(logging.ERROR):
        started = client.post(f"/search-profiles/{profile.id}/searches")
        assert started.status_code == 202, started.text
        runner.wait_until_idle()

    read = client.get(f"/searches/{started.json()['id']}")
    assert read.json()["status"] == "failed"
    assert SECRET_TITLE not in read.text
    assert SECRET_TITLE not in caplog.text
    assert "RuntimeError" in caplog.text


# The limit, the wait and the continuation (RF-10 to RF-14, scenarios 6 and 7). Fictional data,
# a fake clock and fake sources: no real HTTP and no real waiting.

START = datetime(2027, 1, 2, 9, 0, tzinfo=UTC)
EUROPE = SearchAreas(worldwide=False, regions=("europe",), countries=())
EUROPE_COUNTRIES = 52


class _Clock:
    """The time the API uses. The test moves it."""

    def __init__(self, at: datetime) -> None:
        self.at = at

    def now(self) -> datetime:
        return self.at

    def move(self, **delta: int) -> None:
        self.at += timedelta(**delta)


def _country_offer(code: str) -> FoundOffer:
    source = OfferSource(
        source="himalayas",
        external_id=f"fictional-{code}",
        page_url=f"https://jobs.example.test/{code}",
        apply_url=None,
    )
    return FoundOffer(
        title="Backend developer",
        company=f"Company {code}",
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


class _Himalayas:
    """A fictional source read country by country. It gives one offer per country and records
    the countries it yields. With `stop_after`, one call stops after that many countries with a
    limit, and `retry_after` seconds later is the time it gives (None: no time)."""

    def __init__(self, clock: _Clock) -> None:
        self.clock = clock
        self.stop_after: int | None = None
        self.retry_after: int | None = None
        self.calls = 0
        self.yielded: list[str] = []

    def fetch(
        self, job_titles: object, areas: object, done_steps: object = ()
    ) -> Iterator[OfferBatch]:
        self.calls += 1
        countries = country_order(areas)
        asked = [country for country in countries if country not in done_steps]
        done = len(countries) - len(asked)
        read_now = 0
        for code in asked:
            if self.stop_after is not None and read_now == self.stop_after:
                retry_at = None
                if self.retry_after is not None:
                    retry_at = self.clock.now() + timedelta(seconds=self.retry_after)
                raise OfferSourceUnavailableError("himalayas", "rate_limited", retry_at)
            done += 1
            read_now += 1
            self.yielded.append(code)
            yield OfferBatch(
                offers=(_country_offer(code),),
                unknown_places=("Atlantis",),
                countries_done=done,
                countries_total=len(countries),
                finished_step=code,
            )


class _Jobicy:
    """A fictional source with no steps and no offers. It counts its calls."""

    def __init__(self) -> None:
        self.calls = 0

    def fetch(
        self, job_titles: object, areas: object, done_steps: object = ()
    ) -> Iterator[OfferBatch]:
        self.calls += 1
        return iter(())


@pytest.fixture
def timed(empty_database, database_url, api_engines, monkeypatch, runner):
    """An API whose time is a fake clock, with a fake Himalayas and a fake Jobicy."""
    clock = _Clock(START)
    monkeypatch.setattr(bootstrap, "_now", clock.now)
    himalayas, jobicy = _Himalayas(clock), _Jobicy()
    app = _app(database_url, {"jobicy": jobicy, "himalayas": himalayas}, runner)
    client = TestClient(app, base_url=main.OWN_ORIGINS[0])
    return SimpleNamespace(
        clock=clock,
        himalayas=himalayas,
        jobicy=jobicy,
        client=client,
        runner=runner,
        profile=add_profile(empty_database),
        database=empty_database,
    )


def _search(timed, profile_id: UUID | str):
    """Start a search; when it is accepted, wait for it to end, then read it."""
    started = timed.client.post(f"/search-profiles/{profile_id}/searches")
    if started.status_code == 202:
        timed.runner.wait_until_idle()
        return started, timed.client.get(f"/searches/{started.json()['id']}").json()
    return started, None


def _source(read: dict, name: str) -> dict:
    return next(source for source in read["sources"] if source["source"] == name)


def test_a_limit_at_19_of_52_says_incomplete_and_keeps_no_time(timed) -> None:
    timed.himalayas.stop_after = 19

    started, read = _search(timed, timed.profile.id)

    assert started.status_code == 202, started.text
    assert read["status"] == "completed"
    assert read["incomplete"] is True
    himalayas = _source(read, "himalayas")
    assert (
        himalayas["state"],
        himalayas["countries_done"],
        himalayas["countries_total"],
        himalayas["countries_missing"],
        himalayas["complete"],
        himalayas["retry_at"],
    ) == ("failed", 19, EUROPE_COUNTRIES, 33, False, None)
    assert {"source": "himalayas", "code": "rate_limited", "count": None} in read["warnings"]
    assert _source(read, "jobicy")["complete"] is True


def test_a_limit_with_a_wait_keeps_the_time_and_refuses_a_search_before_it(timed) -> None:
    timed.himalayas.stop_after = 19
    timed.himalayas.retry_after = 300
    _, read = _search(timed, timed.profile.id)

    retry_at = START + timedelta(seconds=300)
    assert read["incomplete"] is True
    assert datetime.fromisoformat(_source(read, "himalayas")["retry_at"]) == retry_at

    timed.clock.move(seconds=60)
    refused = timed.client.post(f"/search-profiles/{timed.profile.id}/searches")

    assert refused.status_code == 409, refused.text
    assert _error_code(refused) == "SEARCH_TOO_SOON"
    available = datetime.fromisoformat(refused.json()["error"]["details"][0]["message"])
    assert available == retry_at
    assert timed.himalayas.calls == 1
    assert timed.jobicy.calls == 1


def test_after_the_wait_the_search_asks_only_the_missing_countries_up_to_52(timed) -> None:
    timed.himalayas.stop_after = 19
    timed.himalayas.retry_after = 300
    _, first = _search(timed, timed.profile.id)
    assert _source(first, "himalayas")["countries_missing"] == 33
    assert first["counts"]["new"] == 19

    timed.clock.move(seconds=300)
    timed.himalayas.stop_after = None
    started, second = _search(timed, timed.profile.id)

    assert started.status_code == 202, started.text
    first_part, second_part = timed.himalayas.yielded[:19], timed.himalayas.yielded[19:]
    assert len(second_part) == 33
    assert not set(first_part) & set(second_part)
    assert len(set(first_part + second_part)) == EUROPE_COUNTRIES
    himalayas = _source(second, "himalayas")
    assert (himalayas["state"], himalayas["countries_done"], himalayas["countries_missing"]) == (
        "done",
        EUROPE_COUNTRIES,
        0,
    )
    assert himalayas["complete"] is True
    assert second["incomplete"] is False
    # RF-11: the offers and the warnings of this search count only what it read.
    assert second["counts"]["new"] == 33
    assert second["counts"]["read"] == 33
    unknown = {w["code"]: w["count"] for w in second["warnings"] if w["source"] == "himalayas"}
    assert unknown["unknown_places"] == 33


def test_a_search_in_the_wait_asks_only_the_source_that_is_free(timed) -> None:
    timed.himalayas.stop_after = 19
    timed.himalayas.retry_after = 7200
    _search(timed, timed.profile.id)

    timed.clock.move(hours=1)
    started, read = _search(timed, timed.profile.id)

    assert started.status_code == 202, started.text
    assert timed.jobicy.calls == 2
    assert timed.himalayas.calls == 1
    himalayas = _source(read, "himalayas")
    assert (himalayas["state"], himalayas["countries_done"]) == ("failed", 19)
    assert datetime.fromisoformat(himalayas["retry_at"]) == START + timedelta(seconds=7200)


def test_another_profile_in_the_wait_does_not_ask_himalayas(timed) -> None:
    timed.himalayas.stop_after = 19
    timed.himalayas.retry_after = 300
    _search(timed, timed.profile.id)

    timed.clock.move(seconds=60)
    other = add_profile(timed.database, name="Other")
    started, read = _search(timed, other.id)

    assert started.status_code == 202, started.text
    assert timed.himalayas.calls == 1
    assert timed.jobicy.calls == 2
    himalayas = _source(read, "himalayas")
    assert himalayas["state"] == "failed"
    assert datetime.fromisoformat(himalayas["retry_at"]) == START + timedelta(seconds=300)


def test_an_edited_profile_waits_too_and_after_the_wait_starts_from_the_first_country(
    timed,
) -> None:
    timed.himalayas.stop_after = 19
    timed.himalayas.retry_after = 300
    _search(timed, timed.profile.id)

    edited = dataclasses.replace(timed.profile, version=2, updated_at=START)
    assert PostgresSearchProfileStore(timed.database).replace(edited, expected_version=1)

    timed.clock.move(seconds=60)
    started, read = _search(timed, timed.profile.id)
    assert started.status_code == 202, started.text
    assert read["profile_version"] == 2
    assert timed.himalayas.calls == 1
    assert _source(read, "himalayas")["state"] == "failed"

    timed.clock.move(seconds=240)
    timed.himalayas.stop_after = None
    started, read = _search(timed, timed.profile.id)

    assert started.status_code == 202, started.text
    assert timed.himalayas.calls == 2
    assert len(timed.himalayas.yielded) == 19 + EUROPE_COUNTRIES
    assert _source(read, "himalayas")["countries_done"] == EUROPE_COUNTRIES
