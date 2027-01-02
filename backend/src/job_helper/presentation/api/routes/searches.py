"""Search routes."""

from http import HTTPStatus
from typing import Any
from uuid import UUID

from fastapi import APIRouter

from job_helper.presentation.api.schemas.errors import ErrorResponse
from job_helper.presentation.api.schemas.searches import SearchResponse
from job_helper.presentation.api.services import Services


def _error(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


_INVALID = {422: _error("`INVALID_REQUEST`")}

router = APIRouter(tags=["searches"], responses={503: _error("`DATABASE_UNAVAILABLE`")})


@router.post(
    "/search-profiles/{profile_id}/searches",
    summary="Start a search",
    status_code=HTTPStatus.ACCEPTED,
    responses={
        404: _error("`SEARCH_PROFILE_NOT_FOUND`"),
        409: _error("`SEARCH_ALREADY_RUNNING` or `SEARCH_TOO_SOON`"),
        **_INVALID,
    },
)
def start_search(services: Services, profile_id: UUID) -> SearchResponse:
    """Start a search of the profile and answer at once. It goes on in the background.

    A source that was not read to its end goes on where it stopped. One read less than an
    hour ago, or that asked to wait, is not asked.
    """
    return SearchResponse.model_validate(services.searches.start(profile_id=profile_id))


@router.get(
    "/searches/{search_id}",
    summary="Read a search",
    responses={404: _error("`SEARCH_NOT_FOUND`"), **_INVALID},
)
def load_search(services: Services, search_id: UUID) -> SearchResponse:
    """Return the search with its progress, counters and warnings."""
    return SearchResponse.model_validate(services.searches.load(search_id))


@router.get(
    "/search-profiles/{profile_id}/searches/last",
    summary="Read the last search of a search profile",
    responses={404: _error("`SEARCH_PROFILE_NOT_FOUND` or `SEARCH_NOT_FOUND`"), **_INVALID},
)
def load_last_search(services: Services, profile_id: UUID) -> SearchResponse:
    """Return the search of the profile that started last."""
    return SearchResponse.model_validate(services.searches.load_last(profile_id=profile_id))
