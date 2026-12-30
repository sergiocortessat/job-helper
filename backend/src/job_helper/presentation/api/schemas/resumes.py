"""Requests and responses of the CV routes."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from job_helper.application.resumes.resume_content import (
    BulletContent,
    ProjectContent,
    ResumeContent,
    RoleContent,
    SectionContent,
)


def _without_null_character(value: str) -> str:
    if "\x00" in value:
        raise ValueError("it has a character that cannot be saved")
    return value


FreeText = Annotated[
    str, StringConstraints(strip_whitespace=True), AfterValidator(_without_null_character)
]
ItemId = Annotated[FreeText, Field(description="Keep it to edit an item. Leave it out if new.")]
ResumeName = Annotated[
    FreeText, Field(min_length=1, max_length=100, description="Your name for this CV")
]


class _Body(BaseModel):
    """Unknown and missing fields are errors: a typing mistake must not delete part of the CV."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)


class BulletBody(_Body):
    """A bullet of a project or a job."""

    id: ItemId = ""
    text: FreeText


class SectionBody(_Body):
    """A section, or a group of skills."""

    id: ItemId = ""
    title: FreeText
    text: FreeText
    is_skill: bool


class ProjectBody(_Body):
    """A project."""

    id: ItemId = ""
    title: FreeText
    note: FreeText
    bullets: list[BulletBody]


class RoleBody(_Body):
    """A job."""

    id: ItemId = ""
    title: FreeText
    period: FreeText
    company: FreeText
    location: FreeText
    bullets: list[BulletBody]


class ResumeContentBody(_Body):
    """Everything the CV says."""

    full_name: FreeText
    contact: dict[FreeText, FreeText]
    sections: list[SectionBody]
    projects: list[ProjectBody]
    roles: list[RoleBody]

    def to_content(self) -> ResumeContent:
        """Translate the request for the use cases."""
        return ResumeContent(
            full_name=self.full_name,
            contact=self.contact,
            sections=tuple(
                SectionContent(s.id, s.title, s.text, s.is_skill) for s in self.sections
            ),
            projects=tuple(
                ProjectContent(p.id, p.title, p.note, _bullets(p.bullets)) for p in self.projects
            ),
            roles=tuple(
                RoleContent(r.id, r.title, r.period, r.company, r.location, _bullets(r.bullets))
                for r in self.roles
            ),
        )


class SaveResumeRequest(_Body):
    """A new CV."""

    name: ResumeName
    content: ResumeContentBody


class ReviseResumeRequest(_Body):
    """An edited CV, complete: what is left out is deleted."""

    version: int = Field(description="The version you read before editing")
    name: ResumeName
    content: ResumeContentBody


class ResumeResponse(BaseModel):
    """A saved CV."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    version: int
    created_at: datetime
    updated_at: datetime
    content: ResumeContentBody


class ResumeSummaryResponse(BaseModel):
    """A saved CV in the list."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    version: int
    updated_at: datetime


def _bullets(bullets: list[BulletBody]) -> tuple[BulletContent, ...]:
    return tuple(BulletContent(b.id, b.text) for b in bullets)
