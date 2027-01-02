"""Offer routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter

from job_helper.presentation.api.schemas.errors import ErrorResponse
from job_helper.presentation.api.schemas.offers import (
    MarkOfferRequest,
    MarkOffersRequest,
    MarkOffersResponse,
    OfferResponse,
    ProfileOffersResponse,
)
from job_helper.presentation.api.services import Services


def _error(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


_INVALID = {422: _error("`INVALID_REQUEST`")}
_MARK_NOT_FOUND = {404: _error("`OFFER_NOT_FOUND` or `SEARCH_PROFILE_NOT_FOUND`")}
_PROFILE_NOT_FOUND = {404: _error("`SEARCH_PROFILE_NOT_FOUND`")}

router = APIRouter(tags=["offers"], responses={503: _error("`DATABASE_UNAVAILABLE`")})


@router.get(
    "/search-profiles/{profile_id}/offers",
    summary="List the offers of a search profile",
    responses={**_PROFILE_NOT_FOUND, **_INVALID},
)
def list_profile_offers(services: Services, profile_id: UUID) -> ProfileOffersResponse:
    """Return the new offers that passed the profile, and every offer with another status.

    The new ads of one job in several places are one row.
    """
    return ProfileOffersResponse.model_validate(services.offers.list(profile_id=profile_id))


@router.get(
    "/offers/{offer_id}",
    summary="Read an offer",
    responses={404: _error("`OFFER_NOT_FOUND` or `SEARCH_PROFILE_NOT_FOUND`"), **_INVALID},
)
def load_offer(services: Services, offer_id: UUID, profile_id: UUID | None = None) -> OfferResponse:
    """Return the offer with its description and sources.

    With `profile_id`, the sources come with the best one for that profile first, and the
    description is the text of that one.
    """
    offer = services.offers.load(offer_id, profile_id=profile_id)
    return OfferResponse.model_validate(offer)


@router.post(
    "/offers/{offer_id}/mark",
    summary="Set the status of an offer",
    responses={**_MARK_NOT_FOUND, **_INVALID},
)
def mark_offer(services: Services, offer_id: UUID, request: MarkOfferRequest) -> OfferResponse:
    """Change the status and return the offer. Marking the same status changes nothing.

    With `profile_id`, an offer asked back to `new` gets `saved` if that profile does not
    list it as new: read `status` in the answer.
    """
    marked = services.offers.mark(
        offer_id=offer_id, status=request.status, profile_id=request.profile_id
    )
    return OfferResponse.model_validate(marked)


@router.post(
    "/offers/mark",
    summary="Dismiss several offers, or undo it",
    responses={**_PROFILE_NOT_FOUND, **_INVALID},
)
def mark_offers(services: Services, request: MarkOffersRequest) -> MarkOffersResponse:
    """Change in one step the offers that can be changed, and say which ones they were."""
    marked = services.offers.mark_many(
        offer_ids=request.offer_ids, status=request.status, profile_id=request.profile_id
    )
    return MarkOffersResponse.model_validate(marked)
