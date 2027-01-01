"""Requests and responses of the offer routes.

A response is complete: a detail the source did not give is `null`, or an empty list.
"""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from job_helper.application.offers.offer_content import OfferStatus, SalaryPeriod


class MarkOfferRequest(BaseModel):
    """The new status of an offer."""

    model_config = ConfigDict(extra="forbid")

    status: OfferStatus = Field(
        description='`dismissed` is your "Not for me"; `rejected` means the company said no'
    )


class _Response(BaseModel):
    """Read from the results of the use cases."""

    model_config = ConfigDict(from_attributes=True)


class _OfferFields(_Response):
    """What the list and the single offer share."""

    id: UUID
    title: str
    company: str | None
    worldwide: bool
    regions: list[str]
    countries: list[str]
    workplace: str | None
    status: OfferStatus
    posted_on: date | None
    added_at: datetime
    status_changed_at: datetime


class OfferSummaryResponse(_OfferFields):
    """An offer in the list, with the notices of the search profile."""

    notices: list[str]


class OfferCountsResponse(_Response):
    """How many listed offers are in each status."""

    new: int
    saved: int
    applied: int
    interview: int
    offer: int
    rejected: int
    dismissed: int


class ProfileOffersResponse(_Response):
    """The offers of a search profile, newest saved first, and their counts."""

    counts: OfferCountsResponse
    offers: list[OfferSummaryResponse]


class OfferSourceResponse(_Response):
    """One place the offer was found."""

    source: str
    external_id: str
    page_url: str
    apply_url: str | None


class OfferResponse(_OfferFields):
    """A saved offer with everything that is kept about it."""

    description: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: SalaryPeriod | None
    seniority: str | None
    contract_type: str | None
    closes_on: date | None
    sources: list[OfferSourceResponse]
