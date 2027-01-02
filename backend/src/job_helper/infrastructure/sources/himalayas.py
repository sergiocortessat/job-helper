"""Reads offers from the public search API of Himalayas (implements `OfferFetcher`).

Every search term is asked for offers open to the whole world first. Then every term is
asked for one country before the next one, or without any place when the profile searches the
whole world.
"""

import time
from collections.abc import Callable, Generator, Iterator
from dataclasses import replace
from datetime import UTC, datetime

import httpx

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.offers.title_match import title_matches
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas
from job_helper.domain.search.country_order import country_order
from job_helper.infrastructure.sources.common import Batches, ReadEntry, search_terms
from job_helper.infrastructure.sources.html_text import html_to_text
from job_helper.infrastructure.sources.http import SourceClient, build_http_client
from job_helper.infrastructure.sources.offer_fields import (
    joined_line,
    one_line,
    read_salary,
    read_unix_time,
    web_link,
)
from job_helper.infrastructure.sources.places import Places, read_places
from job_helper.shared.errors import OfferSourceUnavailableError

_SOURCE = "himalayas"
_URL = "https://himalayas.app/jobs/api/search"
_PAGE_SIZE = 20
_MAX_PAGES = 10


class HimalayasFetcher:
    """Offers of Himalayas, one batch per page."""

    def __init__(
        self,
        *,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._transport = transport
        self._clock = clock
        self._sleep = sleep
        self._now = now

    def fetch(
        self,
        job_titles: tuple[JobTitle, ...],
        areas: SearchAreas,
        done_steps: tuple[str, ...] = (),
    ) -> Iterator[OfferBatch]:
        """Yield one batch per page read, and an empty one when a step ends.

        The steps are the worldwide query, each country and, searching the whole world, the
        query without place. The ones in `done_steps` are not asked for.
        Raise `OfferSourceUnavailableError` on failure.
        """
        countries = country_order(areas)
        countries_done = sum(country in done_steps for country in countries)
        terms = search_terms(job_titles)
        with build_http_client(self._transport) as http_client:
            client = SourceClient(_SOURCE, http_client, self._clock, self._sleep, self._now)
            batches = Batches()
            for step, place in _steps(areas, countries):
                if step in done_steps:
                    continue
                progress = {"countries_done": countries_done, "countries_total": len(countries)}
                for term in terms:
                    query = {"q": term, **place}
                    known = yield from self._read_pages(
                        client, query, job_titles, batches, progress
                    )
                    # An unknown country is not asked for its other terms.
                    if not known:
                        break
                if step in countries:
                    countries_done += 1
                yield OfferBatch(
                    offers=(),
                    countries_done=countries_done,
                    countries_total=len(countries),
                    finished_step=step,
                )

    def _read_pages(
        self,
        client: SourceClient,
        query: dict[str, str],
        job_titles: tuple[JobTitle, ...],
        batches: Batches,
        progress: dict[str, int],
    ) -> Generator[OfferBatch, None, bool]:
        """The pages of one query, while the last one had a matching title.

        It returns `False` if the source does not know the country of the query.
        """
        country = query.get("country")
        for page in range(1, _MAX_PAGES + 1):
            answer = client.get_json(
                _URL, {**query, "page": page}, skip_bad_request=country is not None
            )
            if answer is None:
                yield replace(batches.unknown_place(country), **progress)
                return False
            jobs = answer.get("jobs")
            if not isinstance(jobs, list):
                raise OfferSourceUnavailableError(_SOURCE, "bad_answer")
            entries = [_read_entry(job) for job in jobs]
            wants_more = any(
                entry is not None and title_matches(entry.offer.title, job_titles)
                for entry in entries
            ) and not _is_last_page(len(jobs), page, answer.get("totalCount"))
            batch = batches.build(
                entries, now=self._now(), more_left=wants_more and page == _MAX_PAGES
            )
            yield replace(batch, **progress)
            if not wants_more:
                break
        return True


def _steps(areas: SearchAreas, countries: tuple[str, ...]) -> Iterator[tuple[str, dict[str, str]]]:
    """The places to ask for, each with the code of its step."""
    yield "worldwide", {"worldwide": "true"}
    if areas.worldwide:
        yield "any", {}
        return
    for country in countries:
        yield country, {"country": country, "exclude_worldwide": "true"}


def _is_last_page(entry_count: int, page: int, total_count: object) -> bool:
    """A short page is the last one only when `totalCount` says so too."""
    # `True` is an `int` in Python, but not a count.
    is_count = isinstance(total_count, int) and not isinstance(total_count, bool)
    if entry_count >= _PAGE_SIZE or not is_count or total_count < 0:
        return False
    return page * _PAGE_SIZE >= total_count


def _read_entry(job: object) -> ReadEntry | None:
    """One offer of the answer, or `None` without a title, an id or a page link."""
    if not isinstance(job, dict):
        return None
    title = one_line(job.get("title"))
    # The id of Himalayas is the link of the offer's page.
    page_url = web_link(job.get("guid"))
    if title is None or page_url is None:
        return None

    places = _read_restrictions(job.get("locationRestrictions"))
    salary = read_salary(
        job.get("minSalary"),
        job.get("maxSalary"),
        job.get("currency"),
        job.get("salaryPeriod"),
    )
    description = job.get("description")
    posted_at = read_unix_time(job.get("pubDate"))
    closes_at = read_unix_time(job.get("expiryDate"))
    offer = FoundOffer(
        title=title,
        company=one_line(job.get("companyName")),
        worldwide=places.worldwide,
        regions=places.regions,
        countries=places.countries,
        workplace="remote",
        description=html_to_text(description) if isinstance(description, str) else None,
        salary_min=salary.minimum,
        salary_max=salary.maximum,
        salary_currency=salary.currency,
        salary_period=salary.period,
        seniority=joined_line(job.get("seniority")),
        contract_type=joined_line(job.get("employmentType")),
        posted_on=posted_at.date() if posted_at else None,
        closes_on=closes_at.date() if closes_at else None,
        source=OfferSource(
            source=_SOURCE,
            external_id=page_url,
            page_url=page_url,
            apply_url=web_link(job.get("applicationLink")),
        ),
    )
    return ReadEntry(offer, places.unknown, closes_at)


def _read_restrictions(restrictions: object) -> Places:
    """An empty list is the whole world. Without a list, there are no places."""
    if restrictions == []:
        return Places(worldwide=True, regions=(), countries=(), unknown=())
    return read_places(restrictions if isinstance(restrictions, list) else [])
