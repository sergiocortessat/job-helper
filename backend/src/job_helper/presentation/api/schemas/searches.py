"""Responses of the search routes."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from job_helper.application.search.search_content import RunStatus, SourceState, WarningCode


class _Response(BaseModel):
    """Read from the results of the use cases."""

    model_config = ConfigDict(from_attributes=True)


class SearchSourceResponse(_Response):
    """How far the search got with one source."""

    source: str
    state: SourceState
    countries_done: int
    countries_total: int = Field(description="0 for a source that is not read country by country")
    complete: bool = Field(description="The source was read to its end: its state is `done`")
    countries_missing: int = Field(description="`countries_total` minus `countries_done`")
    retry_at: datetime | None = Field(
        description="The source asked not to be asked again before this time"
    )


class SearchCountsResponse(_Response):
    """The offers of the search, each counted once."""

    new: int = Field(description="Listed now, and not listed before the search found them")
    already_listed: int = Field(description="Listed now, and listed before too")
    excluded_by_title: int = Field(description="Not listed because of their title")
    excluded_by_rules: int = Field(
        description=(
            "Not listed because of another rule, or because they are closed. Also the new ads "
            "saved as `dismissed` because the other ads of their group were"
        )
    )
    read: int = Field(description="The sum of the other four")


class SearchWarningResponse(_Response):
    """Something to know about one source. `count` is a number for the codes that have one."""

    source: str
    code: WarningCode
    count: int | None


class SearchResponse(_Response):
    """A search: its progress, counters and warnings."""

    id: UUID
    profile_id: UUID
    profile_version: int
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    sources: list[SearchSourceResponse]
    counts: SearchCountsResponse
    warnings: list[SearchWarningResponse]
    incomplete: bool = Field(
        description="The search ended and did not read everything. `false` while it runs"
    )
