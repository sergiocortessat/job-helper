"""Table of the saved CVs and its repository."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Engine,
    Index,
    Text,
    delete,
    func,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from job_helper.domain.documents.master import (
    MasterBullet,
    MasterCv,
    MasterProject,
    MasterRole,
    MasterSection,
)
from job_helper.domain.resumes.resume import Resume
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.transaction import transaction
from job_helper.shared.errors import (
    DatabaseRejectedDataError,
    ResumeInUseError,
    ResumeNameTakenError,
)

_UNIQUE_NAME = "uq_resumes_name"
# The key of `search_profiles`. It is here because that module imports this one.
PROFILE_RESUME_KEY = "fk_search_profiles_resume_id_resumes"


class ResumeRow(Base):
    """One saved CV. `content` is the whole CV as JSON."""

    __tablename__ = "resumes"
    __table_args__ = (
        CheckConstraint(r"name ~ '\S'", name="name_not_blank"),
        CheckConstraint("jsonb_typeof(content) = 'object'", name="content_is_object"),
        CheckConstraint("version >= 1", name="version_positive"),
        Index(_UNIQUE_NAME, text("lower(name)"), unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PostgresResumeStore:
    """Implements `ResumeStore`."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, resume: Resume) -> None:
        try:
            with transaction(self._engine) as session:
                session.add(
                    ResumeRow(id=resume.id, created_at=resume.created_at, **_values(resume))
                )
        except DatabaseRejectedDataError as error:
            raise _translated(error) from None

    def load(self, resume_id: UUID) -> Resume | None:
        with transaction(self._engine) as session:
            row = session.get(ResumeRow, resume_id)
            return _to_resume(row) if row is not None else None

    def list(self) -> list[Resume]:
        with transaction(self._engine) as session:
            rows = session.scalars(select(ResumeRow).order_by(func.lower(ResumeRow.name)))
            return [_to_resume(row) for row in rows]

    def replace(self, resume: Resume, *, expected_version: int) -> bool:
        statement = (
            update(ResumeRow)
            .where(ResumeRow.id == resume.id, ResumeRow.version == expected_version)
            .values(**_values(resume))
            .returning(ResumeRow.id)
        )
        try:
            with transaction(self._engine) as session:
                return session.scalar(statement) is not None
        except DatabaseRejectedDataError as error:
            raise _translated(error) from None

    def delete(self, resume_id: UUID, *, expected_version: int) -> bool:
        statement = (
            delete(ResumeRow)
            .where(ResumeRow.id == resume_id, ResumeRow.version == expected_version)
            .returning(ResumeRow.id)
        )
        try:
            with transaction(self._engine) as session:
                return session.scalar(statement) is not None
        except DatabaseRejectedDataError as error:
            raise _translated(error) from None


def _translated(error: DatabaseRejectedDataError) -> Exception:
    if error.constraint == _UNIQUE_NAME:
        return ResumeNameTakenError()
    if error.constraint == PROFILE_RESUME_KEY:
        return ResumeInUseError()
    return error


def _values(resume: Resume) -> dict[str, Any]:
    return {
        "name": resume.name,
        "content": _to_json(resume.content),
        "version": resume.version,
        "updated_at": resume.updated_at,
    }


def _to_resume(row: ResumeRow) -> Resume:
    return Resume(
        id=row.id,
        name=row.name,
        content=_from_json(row.content),
        version=row.version,
        # Postgres answers in the time zone of the connection.
        created_at=row.created_at.astimezone(UTC),
        updated_at=row.updated_at.astimezone(UTC),
    )


def _to_json(cv: MasterCv) -> dict[str, Any]:
    def bullets(item: MasterProject | MasterRole) -> list[dict[str, str]]:
        return [{"id": b.id, "text": b.text} for b in item.bullets]

    return {
        "full_name": cv.name,
        # A list, because JSONB does not keep the order of the keys of an object.
        "contact": [{"field": key, "value": value} for key, value in cv.contact.items()],
        "sections": [
            {"id": s.id, "title": s.title, "text": s.text, "is_skill": s.is_skill}
            for s in cv.sections
        ],
        "projects": [
            {"id": p.id, "title": p.title, "note": p.note, "bullets": bullets(p)}
            for p in cv.projects
        ],
        "roles": [
            {
                "id": r.id,
                "title": r.title,
                "period": r.period,
                "company": r.company,
                "location": r.location,
                "bullets": bullets(r),
            }
            for r in cv.roles
        ],
    }


def _from_json(data: dict[str, Any]) -> MasterCv:
    def bullets(item: dict[str, Any]) -> tuple[MasterBullet, ...]:
        return tuple(MasterBullet(b["id"], b["text"]) for b in item["bullets"])

    return MasterCv(
        name=data["full_name"],
        contact={entry["field"]: entry["value"] for entry in data["contact"]},
        sections=tuple(
            MasterSection(s["id"], s["title"], s["text"], s["is_skill"]) for s in data["sections"]
        ),
        projects=tuple(
            MasterProject(p["id"], p["title"], p["note"], bullets(p)) for p in data["projects"]
        ),
        roles=tuple(
            MasterRole(r["id"], r["title"], r["period"], r["company"], r["location"], bullets(r))
            for r in data["roles"]
        ),
    )
