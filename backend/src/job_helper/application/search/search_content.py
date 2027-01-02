"""A search as it leaves the use cases, without domain types."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from job_helper.domain.search.run import RunStatus, SearchRun, SourceProgress, SourceState

# The presentation cannot import the domain, so it takes these types from here.
__all__ = [
    "RunStatus",
    "SearchContent",
    "SearchCountsContent",
    "SearchSourceContent",
    "SearchWarning",
    "SourceState",
    "WarningCode",
    "to_search_content",
]

# The first three say why a source failed.
WarningCode = Literal[
    "no_answer",
    "rate_limited",
    "bad_answer",
    "offers_left_unread",
    "unknown_places",
    "entries_skipped",
]


@dataclass(frozen=True)
class SearchSourceContent:
    """How far the search got with one source."""

    source: str
    state: SourceState
    countries_done: int
    countries_total: int
    complete: bool
    countries_missing: int
    retry_at: datetime | None


@dataclass(frozen=True)
class SearchCountsContent:
    """The counters of a search. `read` is the sum of the other four."""

    new: int
    already_listed: int
    excluded_by_title: int
    excluded_by_rules: int
    read: int


@dataclass(frozen=True)
class SearchWarning:
    """Something the person should know about one source. Some codes come with a number."""

    source: str
    code: WarningCode
    count: int | None = None


@dataclass(frozen=True)
class SearchContent:
    """A search with its progress, counters and warnings."""

    id: UUID
    profile_id: UUID
    profile_version: int
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    sources: tuple[SearchSourceContent, ...]
    counts: SearchCountsContent
    warnings: tuple[SearchWarning, ...]
    incomplete: bool


def to_search_content(run: SearchRun) -> SearchContent:
    """Translate a search from the domain."""
    counts = run.counts
    return SearchContent(
        id=run.id,
        profile_id=run.profile_id,
        profile_version=run.profile_version,
        status=run.status,
        started_at=run.started_at,
        finished_at=run.finished_at,
        sources=tuple(
            SearchSourceContent(
                source=progress.source,
                state=progress.state,
                countries_done=progress.countries_done,
                countries_total=progress.countries_total,
                complete=progress.state == "done",
                countries_missing=progress.countries_total - progress.countries_done,
                retry_at=progress.retry_at,
            )
            for progress in run.sources
        ),
        counts=SearchCountsContent(
            new=counts.new,
            already_listed=counts.already_listed,
            excluded_by_title=counts.excluded_by_title,
            excluded_by_rules=counts.excluded_by_rules,
            read=counts.read,
        ),
        warnings=tuple(warning for progress in run.sources for warning in _warnings(progress)),
        incomplete=run.incomplete,
    )


def _warnings(progress: SourceProgress) -> list[SearchWarning]:
    warnings: list[SearchWarning] = []
    if progress.failure is not None:
        warnings.append(SearchWarning(progress.source, progress.failure))
    if progress.more_left:
        warnings.append(SearchWarning(progress.source, "offers_left_unread"))
    if progress.unknown_places:
        warnings.append(SearchWarning(progress.source, "unknown_places", progress.unknown_places))
    if progress.skipped:
        warnings.append(SearchWarning(progress.source, "entries_skipped", progress.skipped))
    return warnings
