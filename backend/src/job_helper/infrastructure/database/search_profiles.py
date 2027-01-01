"""Table of the search profiles and its repository."""

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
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

from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.resumes import PROFILE_RESUME_KEY, ResumeRow
from job_helper.infrastructure.database.transaction import transaction
from job_helper.shared.errors import (
    DatabaseRejectedDataError,
    ErrorDetail,
    InvalidSearchProfileError,
    SearchProfileNameTakenError,
)

_UNIQUE_NAME = "uq_search_profiles_name"


class SearchProfileRow(Base):
    """One saved search profile. The job titles, filters and areas are JSON."""

    __tablename__ = "search_profiles"
    __table_args__ = (
        CheckConstraint(r"name ~ '\S'", name="name_not_blank"),
        CheckConstraint("work_country ~ '^[A-Z]{2}$'", name="work_country_is_code"),
        CheckConstraint("jsonb_typeof(job_titles) = 'array'", name="job_titles_is_array"),
        CheckConstraint("job_titles <> '[]'", name="job_titles_not_empty"),
        CheckConstraint("jsonb_typeof(filters) = 'object'", name="filters_is_object"),
        CheckConstraint("jsonb_typeof(search_areas) = 'object'", name="search_areas_is_object"),
        CheckConstraint("version >= 1", name="version_positive"),
        Index(_UNIQUE_NAME, text("lower(name)"), unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    resume_id: Mapped[UUID] = mapped_column(ForeignKey(ResumeRow.id))
    work_country: Mapped[str | None] = mapped_column(Text)
    job_titles: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    filters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    search_areas: Mapped[dict[str, Any]] = mapped_column(JSONB)
    looking_for: Mapped[str] = mapped_column(Text)
    version: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PostgresSearchProfileStore:
    """Implements `SearchProfileStore`."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, profile: SearchProfile) -> None:
        try:
            with transaction(self._engine) as session:
                session.add(
                    SearchProfileRow(
                        id=profile.id, created_at=profile.created_at, **_values(profile)
                    )
                )
        except DatabaseRejectedDataError as error:
            raise _translated(error) from None

    def load(self, profile_id: UUID) -> SearchProfile | None:
        with transaction(self._engine) as session:
            row = session.get(SearchProfileRow, profile_id)
            return _to_profile(row) if row is not None else None

    def list(self) -> list[SearchProfile]:
        with transaction(self._engine) as session:
            rows = session.scalars(
                select(SearchProfileRow).order_by(func.lower(SearchProfileRow.name))
            )
            return [_to_profile(row) for row in rows]

    def replace(self, profile: SearchProfile, *, expected_version: int) -> bool:
        statement = (
            update(SearchProfileRow)
            .where(
                SearchProfileRow.id == profile.id,
                SearchProfileRow.version == expected_version,
            )
            .values(**_values(profile))
            .returning(SearchProfileRow.id)
        )
        try:
            with transaction(self._engine) as session:
                return session.scalar(statement) is not None
        except DatabaseRejectedDataError as error:
            raise _translated(error) from None

    def delete(self, profile_id: UUID, *, expected_version: int) -> bool:
        statement = (
            delete(SearchProfileRow)
            .where(
                SearchProfileRow.id == profile_id,
                SearchProfileRow.version == expected_version,
            )
            .returning(SearchProfileRow.id)
        )
        with transaction(self._engine) as session:
            return session.scalar(statement) is not None


def _translated(error: DatabaseRejectedDataError) -> Exception:
    """The two rules a person can break. The others stay as rejected data, by their name."""
    if error.constraint == _UNIQUE_NAME:
        return SearchProfileNameTakenError()
    if error.constraint == PROFILE_RESUME_KEY:
        return InvalidSearchProfileError(
            [ErrorDetail(field="resume_id", message="there is no saved CV with this id")]
        )
    return error


def _values(profile: SearchProfile) -> dict[str, Any]:
    return {
        "name": profile.name,
        "resume_id": profile.resume_id,
        "work_country": profile.work_country,
        "job_titles": [asdict(job) for job in profile.job_titles],
        "filters": asdict(profile.filters),
        "search_areas": asdict(profile.search_areas),
        "looking_for": profile.looking_for,
        "version": profile.version,
        "updated_at": profile.updated_at,
    }


def _to_profile(row: SearchProfileRow) -> SearchProfile:
    return SearchProfile(
        id=row.id,
        name=row.name,
        version=row.version,
        # Postgres answers in the time zone of the connection.
        created_at=row.created_at.astimezone(UTC),
        updated_at=row.updated_at.astimezone(UTC),
        resume_id=row.resume_id,
        work_country=row.work_country,
        job_titles=tuple(JobTitle(job["title"], tuple(job["synonyms"])) for job in row.job_titles),
        filters=_to_filters(row.filters),
        search_areas=SearchAreas(
            worldwide=row.search_areas["worldwide"],
            regions=tuple(row.search_areas["regions"]),
            countries=tuple(row.search_areas["countries"]),
        ),
        looking_for=row.looking_for,
    )


def _to_filters(data: dict[str, Any]) -> Filters:
    return Filters(
        excluded_title_words=tuple(data["excluded_title_words"]),
        excluded_description_words=tuple(data["excluded_description_words"]),
        excluded_technologies=tuple(data["excluded_technologies"]),
        excluded_seniority=tuple(data["excluded_seniority"]),
        excluded_companies=tuple(data["excluded_companies"]),
        excluded_sectors=tuple(data["excluded_sectors"]),
        excluded_contract_types=tuple(data["excluded_contract_types"]),
        accepted_languages=tuple(data["accepted_languages"]),
        workplace=tuple(data["workplace"]),
        max_offer_age_days=data["max_offer_age_days"],
    )
