"""An offer as it leaves the use cases, without domain types."""

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from job_helper.domain.offers.offer import (
    Offer,
    OfferSource,
    OfferStatus,
    SalaryPeriod,
    is_closed,
)

# The presentation cannot import the domain, so it takes these types from here.
__all__ = [
    "GroupAd",
    "OfferCounts",
    "OfferGroup",
    "OfferLink",
    "OfferStatus",
    "OfferSummary",
    "ProfileOffers",
    "SalaryPeriod",
    "SavedOffer",
    "SavedOfferSource",
    "to_saved_offer",
]


@dataclass(frozen=True)
class _ListedFields:
    """What the list says about one offer."""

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
    # Its closing date has passed.
    closed: bool
    # The named countries and those of the named regions, by code.
    open_countries: tuple[str, ...]


@dataclass(frozen=True)
class OfferLink:
    """The page of an offer at one source."""

    source: str
    page_url: str


@dataclass(frozen=True)
class GroupAd(_ListedFields):
    """One ad of a group, with its place as the title writes it and its links."""

    place: str
    # The best one for the profile first.
    links: tuple[OfferLink, ...]


@dataclass(frozen=True)
class OfferGroup:
    """The ads of one job that the list shows as one row."""

    # Without the place.
    title: str
    # The place of the first ad, and whether it has more than the country.
    place: str
    place_has_city: bool
    ad_count: int
    more_ads: int
    notices: tuple[str, ...]
    ads: tuple[GroupAd, ...]


@dataclass(frozen=True)
class OfferSummary(_ListedFields):
    """A row of the list: a saved offer with the notices of one search profile.

    With a group, the offer is the first ad of it.
    """

    group: OfferGroup | None = None


@dataclass(frozen=True)
class OfferCounts:
    """How many rows of the list are in each status. A group counts once."""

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
    # The country the profile works from.
    work_country: str | None


@dataclass(frozen=True)
class SavedOfferSource:
    """One place a saved offer was found, with what that link says about it.

    An unknown link has `worldwide=None`, no places and no closing date.
    """

    source: str
    external_id: str
    page_url: str
    apply_url: str | None
    worldwide: bool | None
    regions: tuple[str, ...]
    countries: tuple[str, ...]
    closes_on: date | None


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
    # Its closing date has passed.
    closed: bool


def to_saved_offer(offer: Offer, *, today: date) -> SavedOffer:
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
        sources=tuple(_to_saved_source(source) for source in offer.sources),
        closed=is_closed(offer.closes_on, today=today),
    )


def _to_saved_source(source: OfferSource) -> SavedOfferSource:
    details = source.details
    return SavedOfferSource(
        source=source.source,
        external_id=source.external_id,
        page_url=source.page_url,
        apply_url=source.apply_url,
        worldwide=details.worldwide if details is not None else None,
        regions=details.regions if details is not None else (),
        countries=details.countries if details is not None else (),
        closes_on=details.closes_on if details is not None else None,
    )
