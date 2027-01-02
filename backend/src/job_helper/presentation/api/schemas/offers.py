"""Requests and responses of the offer routes.

A response is complete: a detail the source did not give is `null`, or an empty list.
"""

from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from job_helper.application.offers.mark_offers import BulkStatus
from job_helper.application.offers.offer_content import OfferStatus, SalaryPeriod


class MarkOfferRequest(BaseModel):
    """The new status of an offer."""

    model_config = ConfigDict(extra="forbid")

    status: OfferStatus = Field(
        description='`dismissed` is your "Not for me"; `rejected` means the company said no'
    )
    profile_id: UUID | None = Field(
        default=None,
        description="With it, `new` becomes `saved` if this profile does not list the offer as new",
    )


class MarkOffersRequest(BaseModel):
    """Several offers to dismiss, or to put back."""

    model_config = ConfigDict(extra="forbid")

    offer_ids: list[UUID] = Field(min_length=1, max_length=500)
    status: BulkStatus = Field(
        description="`dismissed` changes only `new` offers; `new` only `dismissed` ones"
    )
    profile_id: UUID | None = Field(
        default=None,
        description="With it, `new` becomes `saved` if this profile does not list the offer as new",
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
    closed: bool = Field(description="The closing date is before today in UTC")


_OPEN_COUNTRIES = "The named countries and those of the named regions"


class OfferLinkResponse(_Response):
    """The page of an offer at one source."""

    source: str
    page_url: str


class OfferAdResponse(_OfferFields):
    """One ad of a group, with the notices of the search profile."""

    notices: list[str]
    open_countries: list[str] = Field(description=_OPEN_COUNTRIES)
    place: str = Field(description="As the title writes it, without what is not a place")
    links: list[OfferLinkResponse] = Field(description="The best one for the profile first")


class OfferGroupResponse(_Response):
    """The new ads of one job that a company published for several places."""

    title: str = Field(description="Without the place")
    place: str = Field(description="The place of the first ad")
    place_has_city: bool = Field(description="`place` has more than the country")
    ad_count: int
    more_ads: int = Field(description="`ad_count` minus one")
    notices: list[str]
    ads: list[OfferAdResponse] = Field(description="The best one for the profile first")


class OfferSummaryResponse(_OfferFields):
    """A row of the list, with the notices of the search profile."""

    notices: list[str]
    open_countries: list[str] = Field(description=_OPEN_COUNTRIES)
    group: OfferGroupResponse | None = Field(
        description="With it, the row is the first ad of the group"
    )


class MarkOffersResponse(_Response):
    """The offers whose status changed."""

    changed_ids: list[UUID]
    saved_ids: list[UUID] = Field(
        description="The ones of `changed_ids` that were asked back to `new` and went to `saved`"
    )


class OfferCountsResponse(_Response):
    """How many rows of the list are in each status. A group counts once."""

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
    work_country: str | None = Field(description="The country the profile works from")


class OfferSourceResponse(_Response):
    """One place the offer was found, with the places and closing date that it gave."""

    source: str
    external_id: str
    page_url: str
    apply_url: str | None
    worldwide: bool | None = Field(
        description="`null` when the places and closing date of this link were never kept"
    )
    regions: list[str]
    countries: list[str]
    closes_on: date | None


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
