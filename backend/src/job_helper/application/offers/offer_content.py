"""An offer as it leaves the use cases, without domain types."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from job_helper.domain.offers.offer import Offer, OfferStatus, SalaryPeriod

# The presentation cannot import the domain, so it takes these types from here.
__all__ = [
    "OfferCounts",
    "OfferStatus",
    "OfferSummary",
    "ProfileOffers",
    "SalaryPeriod",
    "SavedOffer",
    "SavedOfferSource",
    "to_saved_offer",
]


@dataclass(frozen=True)
class OfferSummary:
    """A saved offer in a list, with the notices of one search profile."""

    id: UUID
    title: str
    company: str | None
    worldwide: bool
    regions: tuple[str, ...]
    countries: tuple[str, ...]
    workplace: str | None
    status: OfferStatus
    posted_on: date | None
    added_at: datetime
    status_changed_at: datetime
    notices: tuple[str, ...]


@dataclass(frozen=True)
class OfferCounts:
    """How many listed offers are in each status."""

    new: int = 0
    saved: int = 0
    applied: int = 0
    interview: int = 0
    offer: int = 0
    rejected: int = 0
    dismissed: int = 0


@dataclass(frozen=True)
class ProfileOffers:
    """The offers listed for a search profile, and their counts."""

    counts: OfferCounts
    offers: tuple[OfferSummary, ...]


@dataclass(frozen=True)
class SavedOfferSource:
    """One place a saved offer was found."""

    source: str
    external_id: str
    page_url: str
    apply_url: str | None


@dataclass(frozen=True)
class SavedOffer:
    """A saved offer with everything that is kept about it."""

    id: UUID
    title: str
    company: str | None
    worldwide: bool
    regions: tuple[str, ...]
    countries: tuple[str, ...]
    workplace: str | None
    description: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: SalaryPeriod | None
    seniority: str | None
    contract_type: str | None
    posted_on: date | None
    closes_on: date | None
    added_at: datetime
    status: OfferStatus
    status_changed_at: datetime
    sources: tuple[SavedOfferSource, ...]


def to_saved_offer(offer: Offer) -> SavedOffer:
    """Translate a saved offer from the domain."""
    return SavedOffer(
        id=offer.id,
        title=offer.title,
        company=offer.company,
        worldwide=offer.worldwide,
        regions=offer.regions,
        countries=offer.countries,
        workplace=offer.workplace,
        description=offer.description,
        salary_min=offer.salary_min,
        salary_max=offer.salary_max,
        salary_currency=offer.salary_currency,
        salary_period=offer.salary_period,
        seniority=offer.seniority,
        contract_type=offer.contract_type,
        posted_on=offer.posted_on,
        closes_on=offer.closes_on,
        added_at=offer.added_at,
        status=offer.status,
        status_changed_at=offer.status_changed_at,
        sources=tuple(
            SavedOfferSource(item.source, item.external_id, item.page_url, item.apply_url)
            for item in offer.sources
        ),
    )
