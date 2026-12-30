"""The use cases the routes can call, already connected by `bootstrap.py`."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from job_helper.application.resumes.resume_content import (
    ResumeContent,
    ResumeSummary,
    SavedResume,
)


@dataclass(frozen=True)
class ResumeServices:
    """Use cases of the CV."""

    preview_import: Callable[[bytes], ResumeContent]
    save: Callable[..., SavedResume]
    list: Callable[[], list[ResumeSummary]]
    load: Callable[[UUID], SavedResume]
    revise: Callable[..., SavedResume]


@dataclass(frozen=True)
class ApiServices:
    """One callable per use case."""

    check_health: Callable[[], None]
    resumes: ResumeServices


def _get_services(request: Request) -> ApiServices:
    return request.app.state.services


Services = Annotated[ApiServices, Depends(_get_services)]
