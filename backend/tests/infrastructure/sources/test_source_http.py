"""Requests to a source: the second try, one wait for a limit, no redirect, pace and limits.

Every request goes to a fake transport, and every wait to a fake clock.
"""

import logging
from collections.abc import Callable, Iterator
from datetime import timedelta

import httpx
import pytest
from _pytest.logging import LogCaptureFixture
from source_fakes import (
    EUROPE,
    NOW,
    FakeClock,
    FakeSource,
    himalayas_page,
    json_response,
)

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas
from job_helper.infrastructure.sources.himalayas import HimalayasFetcher
from job_helper.infrastructure.sources.jobicy import JobicyFetcher
from job_helper.shared.errors import OfferSourceUnavailableError

ONE_TERM = (JobTitle(title="Backend Developer", synonyms=()),)
NO_PLACES = SearchAreas(worldwide=False, regions=(), countries=())


def _himalayas(source: FakeSource, clock: FakeClock) -> HimalayasFetcher:
    return HimalayasFetcher(
        transport=httpx.MockTransport(source),
        clock=clock.now,
        sleep=clock.sleep,
        now=lambda: NOW,
    )


def _run(source: FakeSource, clock: FakeClock) -> list[OfferBatch]:
    """One Himalayas query: one term, no places, so one request per page."""
    return list(_himalayas(source, clock).fetch(ONE_TERM, NO_PLACES))


def _empty(request: httpx.Request) -> httpx.Response:
    return json_response(himalayas_page([]))


class _BrokenBody(httpx.SyncByteStream):
    """An answer whose body times out while it is read."""

    def __iter__(self) -> Iterator[bytes]:
        raise httpx.ReadTimeout("slow body")
        yield b""


def test_a_transport_error_is_tried_once_more_after_five_seconds() -> None:
    clock = FakeClock()
    calls: list[int] = []

    def route(request: httpx.Request) -> httpx.Response | Exception:
        calls.append(1)
        if len(calls) == 1:
            return httpx.ConnectTimeout("slow")
        return _empty(request)

    source = FakeSource(route, clock)
    batches = _run(source, clock)

    assert len(source.requests) == 2
    assert clock.sleeps == [5]
    # One page, then the end of the worldwide step (RF-09).
    assert len(batches) == 2
    assert batches[-1].finished_step == "worldwide"


def test_a_timeout_in_the_body_is_tried_once_more() -> None:
    clock = FakeClock()
    calls: list[int] = []

    def route(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(200, stream=_BrokenBody())
        return _empty(request)

    source = FakeSource(route, clock)
    _run(source, clock)

    assert len(source.requests) == 2
    assert clock.sleeps == [5]


def test_two_transport_errors_stop_with_no_answer_and_no_third_request() -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: httpx.ReadTimeout("slow"), clock)

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == "no_answer"
    assert len(source.requests) == 2
    assert clock.sleeps == [5]


def test_two_server_errors_stop_with_no_answer() -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: json_response({}, status=503), clock)

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == "no_answer"
    assert len(source.requests) == 2


def test_a_server_error_then_an_answer_succeeds() -> None:
    clock = FakeClock()
    calls: list[int] = []

    def route(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return json_response({}, status=500)
        return _empty(request)

    source = FakeSource(route, clock)
    batches = _run(source, clock)

    assert len(source.requests) == 2
    # One page, then the end of the worldwide step (RF-09).
    assert len(batches) == 2
    assert batches[-1].finished_step == "worldwide"


def _redirect() -> httpx.Response:
    return httpx.Response(302, headers={"location": "https://example.org/other"})


def _broken_gzip(body: bytes = b"not gzip") -> httpx.Response:
    # Built inside the fake server, so the decoding error comes from the fetch.
    return httpx.Response(200, headers={"content-encoding": "gzip"}, content=body)


@pytest.mark.parametrize(
    ("make_response", "reason"),
    [
        (_redirect, "bad_answer"),
        (lambda: json_response({}, status=404), "bad_answer"),
        (lambda: json_response({}, status=400), "bad_answer"),
        (lambda: httpx.Response(200, content=b"<html>not json</html>"), "bad_answer"),
        (lambda: json_response([1, 2]), "bad_answer"),
        (lambda: json_response({"jobs": "none"}), "bad_answer"),
        (lambda: json_response({}, status=429), "rate_limited"),
        (lambda: json_response({}, status=429, headers={"Retry-After": "61"}), "rate_limited"),
        (
            lambda: json_response(
                {}, status=429, headers={"Retry-After": "Wed, 21 Oct 2027 07:28:00 GMT"}
            ),
            "rate_limited",
        ),
        (_broken_gzip, "bad_answer"),
    ],
)
def test_other_failures_get_no_second_try(
    make_response: Callable[[], httpx.Response], reason: str
) -> None:
    clock = FakeClock()
    source = FakeSource(lambda r: make_response(), clock)

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == reason
    assert len(source.requests) == 1
    assert clock.sleeps == []


def test_an_answer_over_the_size_limit_is_bad_and_not_retried() -> None:
    clock = FakeClock()
    too_large = b"x" * (5 * 1024 * 1024 + 1)
    source = FakeSource(lambda r: httpx.Response(200, content=too_large), clock)

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == "bad_answer"
    assert len(source.requests) == 1


def test_a_redirect_is_not_followed() -> None:
    clock = FakeClock()
    redirect = httpx.Response(302, headers={"location": "https://example.org/jobs"})
    source = FakeSource(lambda r: redirect, clock)

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == "bad_answer"
    assert [str(r.url).split("?")[0] for r in source.requests] == [
        "https://himalayas.app/jobs/api/search"
    ]


def test_one_wait_for_retry_after_then_the_request_is_repeated() -> None:
    clock = FakeClock()
    calls: list[int] = []

    def route(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return json_response({}, status=429, headers={"Retry-After": "7"})
        return _empty(request)

    source = FakeSource(route, clock)
    batches = _run(source, clock)

    assert len(source.requests) == 2
    assert clock.sleeps == [7]
    # One page, then the end of the worldwide step (RF-09).
    assert len(batches) == 2
    assert batches[-1].finished_step == "worldwide"


def test_a_second_limit_stops_with_rate_limited() -> None:
    clock = FakeClock()
    source = FakeSource(
        lambda r: json_response({}, status=429, headers={"Retry-After": "3"}), clock
    )

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == "rate_limited"
    assert len(source.requests) == 2
    assert clock.sleeps == [3]


def test_requests_are_a_second_apart() -> None:
    clock = FakeClock()
    countries = SearchAreas(worldwide=False, regions=(), countries=("ES", "FR", "DE"))
    source = FakeSource(_empty, clock)
    list(_himalayas(source, clock).fetch(ONE_TERM, countries))

    assert len(source.times) == 4
    gaps = [later - earlier for earlier, later in zip(source.times, source.times[1:], strict=False)]
    assert all(gap >= 1.0 for gap in gaps)
    assert clock.sleeps == [1.0, 1.0, 1.0]


def test_jobicy_uses_the_same_limits() -> None:
    clock = FakeClock()
    calls: list[int] = []

    def route(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            return httpx.ConnectError("refused")
        return json_response({"jobs": [], "hasMore": False})

    source = FakeSource(route, clock)
    batches = list(
        JobicyFetcher(
            transport=httpx.MockTransport(source),
            clock=clock.now,
            sleep=clock.sleep,
            now=lambda: NOW,
        ).fetch(ONE_TERM, EUROPE)
    )

    assert len(source.requests) == 2
    assert clock.sleeps == [5]
    assert len(batches) == 1


def test_logs_and_errors_carry_no_search_term(caplog: LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    clock = FakeClock()
    calls: list[int] = []

    def route(request: httpx.Request) -> httpx.Response | Exception:
        calls.append(1)
        if len(calls) == 1:
            return httpx.ConnectTimeout("Backend Developer slow")
        if len(calls) == 2:
            return json_response({}, status=500)
        return _empty(request)

    source = FakeSource(route, clock)
    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert "Backend" not in str(raised.value)
    assert raised.value.__cause__ is None
    if raised.value.__context__ is not None:
        assert "Backend" not in str(raised.value.__context__)
    assert "Backend Developer" not in caplog.text
    assert "Server Developer" not in caplog.text
    assert "himalayas.app" not in caplog.text


def test_a_failed_decoding_keeps_no_term_in_the_error(caplog: LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    clock = FakeClock()
    source = FakeSource(lambda r: _broken_gzip(b"Backend Developer"), clock)

    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)

    assert raised.value.reason == "bad_answer"
    assert "Backend" not in str(raised.value)
    assert raised.value.__cause__ is None
    if raised.value.__context__ is not None:
        assert "Backend" not in str(raised.value.__context__)
    assert "Backend Developer" not in caplog.text


def test_httpx_does_not_log_the_address_at_info() -> None:
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING


def _limited(retry_after: str | None) -> FakeSource:
    headers = {} if retry_after is None else {"Retry-After": retry_after}
    return FakeSource(lambda r: json_response({}, status=429, headers=headers))


def _retry_at_of(retry_after: str | None):
    clock = FakeClock()
    source = _limited(retry_after)
    with pytest.raises(OfferSourceUnavailableError) as raised:
        _run(source, clock)
    assert raised.value.reason == "rate_limited"
    return raised.value.retry_at


@pytest.mark.parametrize(
    ("retry_after", "expected"),
    [
        # Scenario 6: seconds are counted from now.
        ("300", NOW + timedelta(seconds=300)),
        # An HTTP date is read as it is.
        ("Fri, 01 Jan 2027 00:10:00 GMT", NOW + timedelta(minutes=10)),
        # A date without a zone is read as UTC.
        ("Fri, 01 Jan 2027 00:10:00", NOW + timedelta(minutes=10)),
        # More than 24 hours ahead is kept at 24 hours.
        ("999999", NOW + timedelta(hours=24)),
        ("Sat, 02 Jan 2027 12:00:00 GMT", NOW + timedelta(hours=24)),
    ],
)
def test_a_limit_saves_its_retry_time_at_most_a_day_ahead(retry_after, expected) -> None:
    assert _retry_at_of(retry_after) == expected


@pytest.mark.parametrize(
    "retry_after",
    [
        # Nothing is saved for a time that is past, zero, unreadable or missing.
        "Thu, 31 Dec 2026 23:00:00 GMT",
        "0",
        "soon",
        "1e3",
        None,
    ],
)
def test_a_limit_without_a_usable_time_saves_nothing(retry_after) -> None:
    assert _retry_at_of(retry_after) is None
