"""CV routes."""

from http import HTTPStatus
from typing import Any
from uuid import UUID

from fastapi import APIRouter, UploadFile

from job_helper.application.resumes.preview_resume_import import MAX_FILE_BYTES
from job_helper.presentation.api.schemas.errors import ErrorResponse
from job_helper.presentation.api.schemas.resumes import (
    ResumeContentBody,
    ResumeResponse,
    ResumeSummaryResponse,
    ReviseResumeRequest,
    SaveResumeRequest,
)
from job_helper.presentation.api.services import Services


def _error(description: str) -> dict[str, Any]:
    return {"model": ErrorResponse, "description": description}


_INVALID = {422: _error("`INVALID_REQUEST` or `INVALID_RESUME`")}
_NOT_FOUND = {404: _error("`RESUME_NOT_FOUND`")}

router = APIRouter(
    prefix="/resumes", tags=["resumes"], responses={503: _error("`DATABASE_UNAVAILABLE`")}
)


@router.post(
    "/import-preview",
    summary="Read a CV file without saving it",
    responses={422: _error("`INVALID_REQUEST` or `INVALID_RESUME_FILE`")},
)
def preview_resume_import(services: Services, file: UploadFile) -> ResumeContentBody:
    """Return the fields of a markdown CV. Review them and save them with `POST /resumes`."""
    data = file.file.read(MAX_FILE_BYTES + 1)
    return ResumeContentBody.model_validate(services.resumes.preview_import(data))


@router.post(
    "",
    summary="Save a new CV",
    status_code=HTTPStatus.CREATED,
    responses={409: _error("`RESUME_NAME_TAKEN`"), **_INVALID},
)
def save_resume(services: Services, request: SaveResumeRequest) -> ResumeResponse:
    """Save the CV. Items without an id receive one, and every id stays the same from now on."""
    saved = services.resumes.save(name=request.name, content=request.content.to_content())
    return ResumeResponse.model_validate(saved)


@router.get("", summary="List the saved CVs")
def list_resumes(services: Services) -> list[ResumeSummaryResponse]:
    """Return the saved CVs by name, without their content."""
    return [ResumeSummaryResponse.model_validate(item) for item in services.resumes.list()]


@router.get("/{resume_id}", summary="Read a CV", responses=_NOT_FOUND)
def load_resume(services: Services, resume_id: UUID) -> ResumeResponse:
    """Return the CV with its content and its current version."""
    return ResumeResponse.model_validate(services.resumes.load(resume_id))


@router.post(
    "/{resume_id}/revise",
    summary="Save an edited CV",
    responses={**_NOT_FOUND, 409: _error("`RESUME_CHANGED` or `RESUME_NAME_TAKEN`"), **_INVALID},
)
def revise_resume(
    services: Services, resume_id: UUID, request: ReviseResumeRequest
) -> ResumeResponse:
    """Replace the CV with the edited one. Send it complete: what is left out is deleted."""
    revised = services.resumes.revise(
        resume_id=resume_id,
        version=request.version,
        name=request.name,
        content=request.content.to_content(),
    )
    return ResumeResponse.model_validate(revised)


@router.delete(
    "/{resume_id}",
    summary="Delete a CV",
    status_code=HTTPStatus.NO_CONTENT,
    responses={
        **_NOT_FOUND,
        409: _error("`RESUME_CHANGED` or `RESUME_IN_USE`"),
        422: _error("`INVALID_REQUEST`"),
    },
)
def delete_resume(services: Services, resume_id: UUID, version: int) -> None:
    """Delete the CV for good. Send the version you read. A CV that a profile uses stays."""
    services.resumes.delete(resume_id=resume_id, version=version)
