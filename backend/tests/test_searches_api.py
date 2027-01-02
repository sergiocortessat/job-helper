"""The search routes with the real database and fake job sources. The offers are fictional."""

import logging
import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from offer_data import NOW, add_profile, count_rows

from job_helper import bootstrap, main
from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.search.run import SearchCounts, SearchRun, SourceProgress
from job_helper.infrastructure.database.search_runs import PostgresSearchRunStore
from job_helper.infrastructure.search_thread import SearchThread
from job_helper.presentation.api.app import create_app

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

    def fetch(self, job_titles: object, areas: object) -> Iterator[OfferBatch]:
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

    def fetch(self, job_titles: object, areas: object) -> Iterator[OfferBatch]:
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
