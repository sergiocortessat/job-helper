"""Search profile routes."""

from http import HTTPStatus
from typing import Any
from uuid import UUID

from fastapi import APIRouter

from job_helper.presentation.api.schemas.errors import ErrorResponse
from job_helper.presentation.api.schemas.profiles import (
    ReviseSearchProfileRequest,
    SaveSearchProfileRequest,
    SearchProfileResponse,
    SearchProfileSummaryResponse,
)
from job_helper.presentation.api.services import Services


def _error(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


_INVALID = {422: _error("`INVALID_REQUEST` or `INVALID_SEARCH_PROFILE`")}
_NOT_FOUND = {404: _error("`SEARCH_PROFILE_NOT_FOUND`")}

router = APIRouter(
    prefix="/search-profiles",
    tags=["search profiles"],
    responses={503: _error("`DATABASE_UNAVAILABLE`")},
)


@router.post(
    "",
    summary="Save a new search profile",
    status_code=HTTPStatus.CREATED,
    responses={409: _error("`SEARCH_PROFILE_NAME_TAKEN`"), **_INVALID},
)
def save_search_profile(
    services: Services, request: SaveSearchProfileRequest
) -> SearchProfileResponse:
    """Save the profile. Without `search_areas` it searches in Europe."""
    saved = services.profiles.save(name=request.name, content=request.to_content())
    return SearchProfileResponse.from_saved(saved)


@router.get("", summary="List the search profiles")
def list_search_profiles(services: Services) -> list[SearchProfileSummaryResponse]:
    """Return the saved profiles by name, without their content."""
    return [SearchProfileSummaryResponse.model_validate(item) for item in services.profiles.list()]


@router.get(
    "/{profile_id}",
    summary="Read a search profile",
    responses={**_NOT_FOUND, 422: _error("`INVALID_REQUEST`")},
)
def load_search_profile(services: Services, profile_id: UUID) -> SearchProfileResponse:
    """Return the profile with its content and its current version."""
    return SearchProfileResponse.from_saved(services.profiles.load(profile_id))


@router.post(
    "/{profile_id}/revise",
    summary="Save an edited search profile",
    responses={
        **_NOT_FOUND,
        409: _error("`SEARCH_PROFILE_CHANGED` or `SEARCH_PROFILE_NAME_TAKEN`"),
        **_INVALID,
    },
)
def revise_search_profile(
    services: Services, profile_id: UUID, request: ReviseSearchProfileRequest
) -> SearchProfileResponse:
    """Replace the profile with the edited one. Send every field."""
    revised = services.profiles.revise(
        profile_id=profile_id,
        version=request.version,
        name=request.name,
        content=request.to_content(),
    )
    return SearchProfileResponse.from_saved(revised)


@router.delete(
    "/{profile_id}",
    summary="Delete a search profile",
    status_code=HTTPStatus.NO_CONTENT,
    responses={
        **_NOT_FOUND,
        409: _error("`SEARCH_PROFILE_CHANGED`"),
        422: _error("`INVALID_REQUEST`"),
    },
)
def delete_search_profile(services: Services, profile_id: UUID, version: int) -> None:
    """Delete the profile for good. Send the version you read."""
    services.profiles.delete(profile_id=profile_id, version=version)
