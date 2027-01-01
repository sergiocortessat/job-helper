"""Fictional offers, profiles and areas for the search rules. No network, no database."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from job_helper.domain.offers.offer import FoundOffer, Offer, OfferSource
from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)

TODAY = date(2027, 1, 1)
NOW = datetime(2027, 1, 1, 9, tzinfo=UTC)
EUROPE = SearchAreas(worldwide=False, regions=("europe",), countries=())
WORLDWIDE = SearchAreas(worldwide=True, regions=(), countries=())
NO_FILTERS = Filters(
    excluded_title_words=(),
    excluded_description_words=(),
    excluded_technologies=(),
    excluded_seniority=(),
    excluded_companies=(),
    excluded_sectors=(),
    excluded_contract_types=(),
    accepted_languages=(),
    workplace=(),
    max_offer_age_days=None,
)


def make_source(source: str = "example-board", external_id: str = "job-1") -> OfferSource:
    return OfferSource(
        source=source,
        external_id=external_id,
        page_url=f"https://example.com/jobs/{external_id}",
        apply_url=None,
    )


def make_found(**changes: Any) -> FoundOffer:
    """A remote offer with every detail, so a test only names what it checks."""
    fields: dict[str, Any] = {
        "title": "Backend Developer",
        "company": "Example Labs",
        "worldwide": False,
        "regions": (),
        "countries": (),
        "workplace": "remote",
        "description": "We build example APIs.",
        "salary_min": 50000.0,
        "salary_max": 60000.0,
        "salary_currency": "EUR",
        "salary_period": "annual",
        "seniority": "Mid-level",
        "contract_type": "Full-time",
        "posted_on": TODAY - timedelta(days=1),
        "closes_on": None,
        "source": make_source(),
    }
    return FoundOffer(**{**fields, **changes})


def make_saved(found: FoundOffer, **changes: Any) -> Offer:
    """A saved offer made from a found one. The app's own fields are fixed."""
    fields: dict[str, Any] = {
        "id": UUID("00000000-0000-4000-8000-000000000001"),
        "title": found.title,
        "company": found.company,
        "worldwide": found.worldwide,
        "regions": found.regions,
        "countries": found.countries,
        "workplace": found.workplace,
        "description": found.description,
        "salary_min": found.salary_min,
        "salary_max": found.salary_max,
        "salary_currency": found.salary_currency,
        "salary_period": found.salary_period,
        "seniority": found.seniority,
        "contract_type": found.contract_type,
        "posted_on": found.posted_on,
        "closes_on": found.closes_on,
        "added_at": NOW,
        "status": "saved",
        "status_changed_at": NOW,
        "sources": (found.source,),
    }
    return Offer(**{**fields, **changes})


def make_filters(**changes: Any) -> Filters:
    return Filters(**{**NO_FILTERS.__dict__, **changes})


def make_profile(
    *,
    work_country: str | None = None,
    filters: Filters = NO_FILTERS,
    areas: SearchAreas = WORLDWIDE,
) -> SearchProfile:
    return SearchProfile(
        id=UUID("00000000-0000-4000-8000-000000000002"),
        name="Example search",
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=UUID("00000000-0000-4000-8000-000000000003"),
        work_country=work_country,
        job_titles=(JobTitle(title="Backend Developer", synonyms=("Server Engineer",)),),
        filters=filters,
        search_areas=areas,
        looking_for="Example work",
    )


def make_areas(
    *, worldwide: bool, regions: tuple[str, ...], countries: tuple[str, ...]
) -> SearchAreas:
    return SearchAreas(worldwide=worldwide, regions=regions, countries=countries)
