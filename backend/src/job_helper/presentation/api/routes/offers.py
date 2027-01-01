"""Offer routes."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter

from job_helper.presentation.api.schemas.errors import ErrorResponse
from job_helper.presentation.api.schemas.offers import (
    MarkOfferRequest,
    OfferResponse,
    ProfileOffersResponse,
)
from job_helper.presentation.api.services import Services


def _error(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


_INVALID = {422: _error("`INVALID_REQUEST`")}
_NOT_FOUND = {404: _error("`OFFER_NOT_FOUND`")}

router = APIRouter(tags=["offers"], responses={503: _error("`DATABASE_UNAVAILABLE`")})


@router.get(
    "/search-profiles/{profile_id}/offers",
    summary="List the offers of a search profile",
    responses={404: _error("`SEARCH_PROFILE_NOT_FOUND`"), **_INVALID},
)
def list_profile_offers(services: Services, profile_id: UUID) -> ProfileOffersResponse:
    """Return the new offers that passed the profile, and every offer with another status."""
    return ProfileOffersResponse.model_validate(services.offers.list(profile_id=profile_id))


@router.get(
    "/offers/{offer_id}",
    summary="Read an offer",
    responses={**_NOT_FOUND, **_INVALID},
)
def load_offer(services: Services, offer_id: UUID) -> OfferResponse:
    """Return the offer with its description and sources."""
    return OfferResponse.model_validate(services.offers.load(offer_id))


@router.post(
    "/offers/{offer_id}/mark",
    summary="Set the status of an offer",
    responses={**_NOT_FOUND, **_INVALID},
)
def mark_offer(services: Services, offer_id: UUID, request: MarkOfferRequest) -> OfferResponse:
    """Change the status and return the offer. Marking the same status changes nothing."""
    marked = services.offers.mark(offer_id=offer_id, status=request.status)
    return OfferResponse.model_validate(marked)
