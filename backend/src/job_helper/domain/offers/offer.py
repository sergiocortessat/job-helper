"""An offer, where it was found and what a search profile says about it."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, get_args
from uuid import UUID

# `dismissed` is the person saying "Not for me"; `rejected` is the company saying no.
OfferStatus = Literal["new", "saved", "applied", "interview", "offer", "rejected", "dismissed"]
OFFER_STATUSES: tuple[OfferStatus, ...] = get_args(OfferStatus)

SalaryPeriod = Literal["hourly", "weekly", "fortnightly", "monthly", "annual"]
SALARY_PERIODS: tuple[SalaryPeriod, ...] = get_args(SalaryPeriod)


def is_closed(closes_on: date | None, *, today: date) -> bool:
    """Say whether the closing date has passed. Without one, an offer is not closed."""
    return closes_on is not None and closes_on < today


@dataclass(frozen=True)
class CopyDetails:
    """What one link says about the offer: its places, its text and when it closes."""

    worldwide: bool
    regions: tuple[str, ...]
    countries: tuple[str, ...]
    description: str | None
    closes_on: date | None


@dataclass(frozen=True)
class OfferSource:
    """One place an offer was found. The links are kept exactly as they were received."""

    source: str
    external_id: str
    page_url: str
    apply_url: str | None
    # None while they are unknown: they were never kept for this link.
    details: CopyDetails | None = None


@dataclass(frozen=True)
class FoundOffer:
    """An offer as one source gives it, before it is saved.

    A detail the source did not give is `None`, or an empty tuple.
    """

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
    source: OfferSource


@dataclass(frozen=True)
class Offer:
    """A saved offer. A detail the source did not give is `None`, or an empty tuple."""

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
    sources: tuple[OfferSource, ...]


@dataclass(frozen=True)
class Evaluation:
    """What the filters of one search profile say about one offer."""

    offer_id: UUID
    profile_id: UUID
    passed: bool
    excluded_rule: str | None
    notices: tuple[str, ...]
