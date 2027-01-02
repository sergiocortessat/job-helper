"""Table of the searches and its repository."""

from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Engine,
    ForeignKey,
    Index,
    Text,
    select,
    text,
    update,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from job_helper.domain.search.run import RUN_STATUSES, SearchCounts, SearchRun, SourceProgress
from job_helper.infrastructure.database.base import Base
from job_helper.infrastructure.database.search_profiles import SearchProfileRow
from job_helper.infrastructure.database.transaction import transaction
from job_helper.shared.errors import (
    DatabaseRejectedDataError,
    SearchAlreadyRunningError,
    SearchProfileNotFoundError,
)

_ONE_RUNNING = "uq_search_runs_one_running"
_PROFILE_KEY = "fk_search_runs_profile_id_search_profiles"
_STATUSES = ", ".join(f"'{status}'" for status in RUN_STATUSES)
# The fields of a source's progress that are times, kept as ISO text inside the JSON.
_PROGRESS_TIMES = ("since", "done_at", "retry_at")
# A source asks to wait at most a day, and a search takes far less than another one.
_SEARCHES_THAT_CAN_STILL_WAIT = timedelta(hours=48)


class SearchRunRow(Base):
    """One search. It holds ids, codes, numbers and times, never text of an offer or profile."""

    __tablename__ = "search_runs"
    __table_args__ = (
        CheckConstraint(f"status IN ({_STATUSES})", name="status_is_known"),
        CheckConstraint(
            "(finished_at IS NULL) = (status = 'running')", name="finished_when_not_running"
        ),
        CheckConstraint("jsonb_typeof(sources) = 'array'", name="sources_is_array"),
        CheckConstraint(
            "new_count >= 0 AND already_listed_count >= 0 "
            "AND excluded_by_title_count >= 0 AND excluded_by_rules_count >= 0",
            name="counts_not_negative",
        ),
        # Only one search runs at a time.
        Index(_ONE_RUNNING, "status", unique=True, postgresql_where=text("status = 'running'")),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    profile_id: Mapped[UUID] = mapped_column(
        ForeignKey(SearchProfileRow.id, ondelete="CASCADE"), index=True
    )
    profile_version: Mapped[int]
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    new_count: Mapped[int]
    already_listed_count: Mapped[int]
    excluded_by_title_count: Mapped[int]
    excluded_by_rules_count: Mapped[int]


class PostgresSearchRunStore:
    """Implements `SearchRunStore`."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def add(self, run: SearchRun) -> None:
        try:
            with transaction(self._engine) as session:
                session.add(
                    SearchRunRow(
                        id=run.id,
                        profile_id=run.profile_id,
                        profile_version=run.profile_version,
                        started_at=run.started_at,
                        **_progress(run),
                    )
                )
        except DatabaseRejectedDataError as error:
            if error.constraint == _ONE_RUNNING:
                raise SearchAlreadyRunningError() from None
            if error.constraint == _PROFILE_KEY:
                raise SearchProfileNotFoundError() from None
            raise

    def load(self, search_id: UUID) -> SearchRun | None:
        with transaction(self._engine) as session:
            row = session.get(SearchRunRow, search_id)
            return _to_run(row) if row is not None else None

    def load_last(self, profile_id: UUID) -> SearchRun | None:
        statement = (
            select(SearchRunRow)
            .where(SearchRunRow.profile_id == profile_id)
            .order_by(SearchRunRow.started_at.desc(), SearchRunRow.id)
            .limit(1)
        )
        with transaction(self._engine) as session:
            row = session.scalar(statement)
            return _to_run(row) if row is not None else None

    def load_retry_times(self, now: datetime) -> dict[str, datetime]:
        statement = select(SearchRunRow.sources).where(
            SearchRunRow.started_at >= now - _SEARCHES_THAT_CAN_STILL_WAIT
        )
        latest: dict[str, datetime] = {}
        with transaction(self._engine) as session:
            for sources in session.scalars(statement):
                for progress in map(_to_source_progress, sources):
                    retry_at = progress.retry_at
                    if retry_at is None or retry_at <= now:
                        continue
                    latest[progress.source] = max(retry_at, latest.get(progress.source, retry_at))
        return latest

    def save_progress(self, run: SearchRun) -> bool:
        statement = (
            update(SearchRunRow)
            .where(SearchRunRow.id == run.id, SearchRunRow.status == "running")
            .values(**_progress(run))
            .returning(SearchRunRow.id)
        )
        with transaction(self._engine) as session:
            return session.scalar(statement) is not None

    def interrupt_running(self, at: datetime) -> None:
        statement = (
            update(SearchRunRow)
            .where(SearchRunRow.status == "running")
            .values(status="interrupted", finished_at=at)
        )
        with transaction(self._engine) as session:
            session.execute(statement)


def _progress(run: SearchRun) -> dict[str, Any]:
    """The columns that change while a search runs."""
    return {
        "status": run.status,
        "finished_at": run.finished_at,
        "sources": [_to_json(progress) for progress in run.sources],
        "new_count": run.counts.new,
        "already_listed_count": run.counts.already_listed,
        "excluded_by_title_count": run.counts.excluded_by_title,
        "excluded_by_rules_count": run.counts.excluded_by_rules,
    }


def _to_json(progress: SourceProgress) -> dict[str, Any]:
    data = asdict(progress)
    for name in _PROGRESS_TIMES:
        if data[name] is not None:
            data[name] = data[name].isoformat()
    return data


def _to_source_progress(data: dict[str, Any]) -> SourceProgress:
    """A row saved before a field existed gets the default of that field."""
    values = dict(data)
    values["done_steps"] = tuple(values.get("done_steps", ()))
    for name in _PROGRESS_TIMES:
        if values.get(name) is not None:
            values[name] = datetime.fromisoformat(values[name])
    return SourceProgress(**values)


def _to_run(row: SearchRunRow) -> SearchRun:
    return SearchRun(
        id=row.id,
        profile_id=row.profile_id,
        profile_version=row.profile_version,
        status=row.status,
        # Postgres answers in the time zone of the connection.
        started_at=row.started_at.astimezone(UTC),
        finished_at=row.finished_at.astimezone(UTC) if row.finished_at is not None else None,
        sources=tuple(_to_source_progress(progress) for progress in row.sources),
        counts=SearchCounts(
            new=row.new_count,
            already_listed=row.already_listed_count,
            excluded_by_title=row.excluded_by_title_count,
            excluded_by_rules=row.excluded_by_rules_count,
        ),
    )
