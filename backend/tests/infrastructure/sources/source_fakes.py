"""Fakes for the job source tests: a scripted server, a fake clock and fictional answers.

No test reaches the network. The answers use `example.com` links and invented companies.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx

from job_helper.domain.offers.offer import FoundOffer
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas

NOW = datetime(2027, 1, 1, tzinfo=UTC)
NOW_UNIX = 1_798_761_600  # 2027-01-01 00:00 UTC in seconds
ONE_MONTH_UNIX = 30 * 24 * 3600

BACKEND = JobTitle(title="Backend Developer", synonyms=("Server Developer",))
EUROPE = SearchAreas(worldwide=False, regions=("europe",), countries=())
WORLDWIDE = SearchAreas(worldwide=True, regions=(), countries=())

Route = Callable[[httpx.Request], httpx.Response | Exception]


class FakeClock:
    """A clock that moves only when something sleeps. Its `sleep` records each wait."""

    def __init__(self) -> None:
        self.current = 1_000.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.current += seconds


class FakeSource:
    """Answers each request with what `route` returns, or raises what it returns.

    It keeps every request and the fake time when it arrived.
    """

    def __init__(self, route: Route, clock: FakeClock | None = None) -> None:
        self._route = route
        self._clock = clock
        self.requests: list[httpx.Request] = []
        self.times: list[float] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.times.append(self._clock.now() if self._clock else 0.0)
        answer = self._route(request)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def to_path(self, path: str) -> list[httpx.Request]:
        """The requests whose address has this path."""
        return [request for request in self.requests if request.url.path == path]


def params_of(request: httpx.Request) -> dict[str, str]:
    """The query parameters of a request, as text."""
    return dict(request.url.params)


def json_response(
    body: object, status: int = 200, headers: dict[str, str] | None = None
) -> httpx.Response:
    # ASCII escapes keep lone surrogates, which a JSON text cannot hold as characters.
    content = json.dumps(body).encode("ascii")
    return httpx.Response(
        status, content=content, headers={"content-type": "application/json", **(headers or {})}
    )


def himalayas_job(number: int = 1, **overrides: Any) -> dict[str, Any]:
    """A fictional Himalayas entry, open until one month after `NOW`."""
    job: dict[str, Any] = {
        "title": "Backend Developer",
        "companyName": f"Example Company {number}",
        "guid": f"https://example.com/himalayas/{number}",
        "applicationLink": f"https://example.com/apply/{number}",
        "employmentType": "Full Time",
        "seniority": ["Senior"],
        "minSalary": 50_000,
        "maxSalary": 70_000,
        "currency": "EUR",
        "salaryPeriod": "year",
        "description": "<p>Build the <b>APIs</b>.</p>",
        "pubDate": NOW_UNIX - 86_400,
        "expiryDate": NOW_UNIX + ONE_MONTH_UNIX,
        "locationRestrictions": [],
    }
    job.update(overrides)
    return job


def himalayas_page(jobs: list[dict[str, Any]], total: object = None) -> dict[str, Any]:
    """A Himalayas answer. With `total` None, the answer has no `totalCount`."""
    answer: dict[str, Any] = {"jobs": jobs}
    if total is not None:
        answer["totalCount"] = total
    return answer


def jobicy_job(number: int = 1, **overrides: Any) -> dict[str, Any]:
    """A fictional Jobicy entry."""
    job: dict[str, Any] = {
        "id": 1000 + number,
        "url": f"https://example.com/jobicy/{number}",
        "jobTitle": "Backend Developer",
        "companyName": f"Example Company {number}",
        "jobGeo": "Spain",
        "jobType": ["full-time"],
        "jobLevel": "Senior",
        "salaryMin": 40_000,
        "salaryMax": 60_000,
        "salaryCurrency": "EUR",
        "salaryPeriod": "yearly",
        "jobDescription": "<p>Write the <i>services</i>.</p>",
        "pubDate": "2026-12-30T10:00:00",
        "expiryDate": "2027-01-30T10:00:00",
    }
    job.update(overrides)
    return job


def assert_same_shape(offer: object) -> None:
    """Both sources give the same type of offer, with the same fields."""
    assert isinstance(offer, FoundOffer)
    assert offer.workplace == "remote"
    assert offer.source.page_url.startswith("https://")
