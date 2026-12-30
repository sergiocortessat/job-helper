"""The CV as it enters and leaves the use cases, without domain types."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from job_helper.domain.documents.master import (
    MasterBullet,
    MasterCv,
    MasterProject,
    MasterRole,
    MasterSection,
)
from job_helper.domain.resumes.resume import Resume


@dataclass(frozen=True)
class BulletContent:
    """A bullet. `id` is empty when it is new, here and in every other item."""

    id: str
    text: str


@dataclass(frozen=True)
class SectionContent:
    """A section, or a group of skills."""

    id: str
    title: str
    text: str
    is_skill: bool


@dataclass(frozen=True)
class ProjectContent:
    """A project with its note and bullets."""

    id: str
    title: str
    note: str
    bullets: tuple[BulletContent, ...]


@dataclass(frozen=True)
class RoleContent:
    """A job with its bullets."""

    id: str
    title: str
    period: str
    company: str
    location: str
    bullets: tuple[BulletContent, ...]


@dataclass(frozen=True)
class ResumeContent:
    """Everything the CV says."""

    full_name: str
    contact: Mapping[str, str]
    sections: tuple[SectionContent, ...]
    projects: tuple[ProjectContent, ...]
    roles: tuple[RoleContent, ...]


@dataclass(frozen=True)
class SavedResume:
    """A saved CV with its content."""

    id: UUID
    name: str
    version: int
    created_at: datetime
    updated_at: datetime
    content: ResumeContent


@dataclass(frozen=True)
class ResumeSummary:
    """A saved CV in a list, without its content."""

    id: UUID
    name: str
    version: int
    updated_at: datetime


def to_master(content: ResumeContent) -> MasterCv:
    """Translate the content to the domain."""
    return MasterCv(
        name=content.full_name,
        contact=content.contact,
        sections=tuple(MasterSection(s.id, s.title, s.text, s.is_skill) for s in content.sections),
        projects=tuple(
            MasterProject(p.id, p.title, p.note, _master_bullets(p.bullets))
            for p in content.projects
        ),
        roles=tuple(
            MasterRole(r.id, r.title, r.period, r.company, r.location, _master_bullets(r.bullets))
            for r in content.roles
        ),
    )


def from_master(master: MasterCv) -> ResumeContent:
    """Translate the content from the domain."""
    return ResumeContent(
        full_name=master.name,
        contact=dict(master.contact),
        sections=tuple(SectionContent(s.id, s.title, s.text, s.is_skill) for s in master.sections),
        projects=tuple(
            ProjectContent(p.id, p.title, p.note, _content_bullets(p.bullets))
            for p in master.projects
        ),
        roles=tuple(
            RoleContent(r.id, r.title, r.period, r.company, r.location, _content_bullets(r.bullets))
            for r in master.roles
        ),
    )


def to_saved_resume(resume: Resume) -> SavedResume:
    """Translate a saved CV from the domain."""
    return SavedResume(
        id=resume.id,
        name=resume.name,
        version=resume.version,
        created_at=resume.created_at,
        updated_at=resume.updated_at,
        content=from_master(resume.content),
    )


def _master_bullets(bullets: tuple[BulletContent, ...]) -> tuple[MasterBullet, ...]:
    return tuple(MasterBullet(b.id, b.text) for b in bullets)


def _content_bullets(bullets: tuple[MasterBullet, ...]) -> tuple[BulletContent, ...]:
    return tuple(BulletContent(b.id, b.text) for b in bullets)
