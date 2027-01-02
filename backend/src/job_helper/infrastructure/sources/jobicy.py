"""Reads offers from the public jobs API of Jobicy (implements `OfferFetcher`).

All titles and places go in one request. Its next pages are asked with the cursor that Jobicy
gives.
"""

import re
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import httpx

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.profiles.search_profile import JobTitle, SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES
from job_helper.infrastructure.sources.common import Batches, ReadEntry, search_terms
from job_helper.infrastructure.sources.html_text import html_to_text
from job_helper.infrastructure.sources.http import SourceClient, build_http_client
from job_helper.infrastructure.sources.offer_fields import (
    joined_line,
    one_line,
    read_iso_time,
    read_salary,
    web_link,
)
from job_helper.infrastructure.sources.places import read_places
from job_helper.shared.errors import OfferSourceUnavailableError

_SOURCE = "jobicy"
_URL = "https://jobicy.com/api/jobs"
_PAGE_SIZE = 100
_MAX_PAGES = 5
_MIN_TAG_LENGTH = 2
_MAX_TAG_LENGTH = 140
# They would split a term or change how Jobicy reads it.
_COMMAS_AND_QUOTES = re.compile("[,\"'\u2018\u2019\u201c\u201d]")

# The countries Jobicy can be asked for.
_COUNTRY_SLUGS = {
    "AE": "united-arab-emirates",
    "AR": "argentina",
    "AT": "austria",
    "AU": "australia",
    "BE": "belgium",
    "BG": "bulgaria",
    "BR": "brazil",
    "CA": "canada",
    "CH": "switzerland",
    "CN": "china",
    "CR": "costa-rica",
    "CY": "cyprus",
    "CZ": "czechia",
    "DE": "germany",
    "DK": "denmark",
    "EE": "estonia",
    "ES": "spain",
    "FI": "finland",
    "FR": "france",
    "GB": "uk",
    "GR": "greece",
    "HK": "hong-kong",
    "HR": "croatia",
    "HU": "hungary",
    "IE": "ireland",
    "IL": "israel",
    "IT": "italy",
    "JP": "japan",
    "KR": "south-korea",
    "LT": "lithuania",
    "LV": "latvia",
    "MX": "mexico",
    "MY": "malaysia",
    "NL": "netherlands",
    "NO": "norway",
    "NZ": "new-zealand",
    "PH": "philippines",
    "PL": "poland",
    "PT": "portugal",
    "RO": "romania",
    "RS": "serbia",
    "SE": "sweden",
    "SG": "singapore",
    "SI": "slovenia",
    "SK": "slovakia",
    "TH": "thailand",
    "TR": "turkiye",
    "UA": "ukraine",
    "US": "usa",
    "VN": "vietnam",
}
# The wider names of Jobicy that hold each region of a profile.
_REGION_SLUGS = {
    "europe": ("europe", "emea"),
    "middle_east": ("emea",),
    "africa": ("emea",),
    "asia": ("apac",),
    "oceania": ("apac",),
    "latin_america": ("latam",),
}


class JobicyFetcher:
    """Offers of Jobicy, one batch per page."""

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
        """Yield one batch per page read. Raise `OfferSourceUnavailableError` on failure.

        It is not read in steps, so `done_steps` changes nothing.
        """
        with build_http_client(self._transport) as http_client:
            client = SourceClient(_SOURCE, http_client, self._clock, self._sleep, self._now)
            batches = Batches()
            geo = _geo(areas)
            for tag in _tags(search_terms(job_titles)):
                params: dict[str, str | int] = {"count": _PAGE_SIZE}
                if geo:
                    params["geo"] = geo
                if len(tag) >= _MIN_TAG_LENGTH:
                    params["tag"] = tag
                yield from self._read_pages(client, params, batches)

    def _read_pages(
        self, client: SourceClient, params: dict[str, str | int], batches: Batches
    ) -> Iterator[OfferBatch]:
        """The pages of one query, following the cursor of each answer."""
        cursor_params: dict[str, str] = {}
        for page in range(1, _MAX_PAGES + 1):
            answer = client.get_json(_URL, {**params, **cursor_params})
            jobs = answer.get("jobs")
            if not isinstance(jobs, list):
                raise OfferSourceUnavailableError(_SOURCE, "bad_answer")
            has_more = answer.get("hasMore") is True
            cursor = answer.get("nextCursor")
            has_cursor = isinstance(cursor, str) and cursor != ""
            more_left = has_more and (page == _MAX_PAGES or not has_cursor)
            yield batches.build(
                [_read_entry(job) for job in jobs], now=self._now(), more_left=more_left
            )
            if not has_more or more_left:
                return
            cursor_params = {"cursor": cursor}


def _tags(terms: list[str]) -> list[str]:
    """The terms joined with commas, in as few groups of the allowed length as needed."""
    groups: list[str] = []
    cleaned = (" ".join(_COMMAS_AND_QUOTES.sub(" ", term).split()) for term in terms)
    for term in dict.fromkeys(_shortened(term) for term in cleaned if term):
        if groups and len(groups[-1]) + 1 + len(term) <= _MAX_TAG_LENGTH:
            groups[-1] += f",{term}"
        else:
            groups.append(term)
    return groups


def _shortened(term: str) -> str:
    """A term that is too long, cut after its last whole word that fits."""
    if len(term) <= _MAX_TAG_LENGTH:
        return term
    # One character more shows whether the cut falls at the end of a word.
    start = term[: _MAX_TAG_LENGTH + 1]
    if " " in start:
        return start.rsplit(" ", 1)[0]
    return term[:_MAX_TAG_LENGTH]


def _geo(areas: SearchAreas) -> str | None:
    """The places to ask for, or `None` to ask for any place."""
    if areas.worldwide:
        return None
    region_countries = set().union(*(REGION_COUNTRIES[region] for region in areas.regions))
    countries = dict.fromkeys([*sorted(areas.countries), *sorted(region_countries)])
    slugs = [_COUNTRY_SLUGS[code] for code in countries if code in _COUNTRY_SLUGS]

    for region, names in _REGION_SLUGS.items():
        holds_a_country = REGION_COUNTRIES[region].intersection(areas.countries)
        if region in areas.regions or holds_a_country:
            slugs.extend(names)
    return ",".join(dict.fromkeys(slugs)) or None


def _read_entry(job: object) -> ReadEntry | None:
    """One offer of the answer, or `None` without a title, an id or a page link."""
    if not isinstance(job, dict):
        return None
    title = one_line(job.get("jobTitle"))
    external_id = _read_id(job.get("id"))
    page_url = web_link(job.get("url"))
    if title is None or external_id is None or page_url is None:
        return None

    geo = job.get("jobGeo")
    places = read_places(geo.split(",") if isinstance(geo, str) else [])
    salary = read_salary(
        job.get("salaryMin"),
        job.get("salaryMax"),
        job.get("salaryCurrency"),
        job.get("salaryPeriod"),
    )
    level = joined_line(job.get("jobLevel"))
    description = job.get("jobDescription")
    posted_at = read_iso_time(job.get("pubDate"))
    closes_at = read_iso_time(job.get("expiryDate"))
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
        # "Any" says that no level is asked for.
        seniority=None if level == "Any" else level,
        contract_type=joined_line(job.get("jobType")),
        posted_on=posted_at.date() if posted_at else None,
        closes_on=closes_at.date() if closes_at else None,
        source=OfferSource(
            source=_SOURCE, external_id=external_id, page_url=page_url, apply_url=None
        ),
    )
    return ReadEntry(offer, places.unknown, closes_at)


def _read_id(value: object) -> str | None:
    # `True` is an `int` in Python, but not an id.
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return one_line(value)
