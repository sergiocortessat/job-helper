"""One search: the sources it reads, how far it got and what it counted."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal, get_args
from uuid import UUID

# The sources a search asks, in this order.
SEARCH_SOURCES = ("jobicy", "himalayas")
# The ones asked country by country.
COUNTRY_SOURCES = ("himalayas",)

RunStatus = Literal["running", "completed", "interrupted", "failed"]
RUN_STATUSES: tuple[RunStatus, ...] = get_args(RunStatus)

SourceState = Literal["pending", "running", "done", "failed"]

SourceFailure = Literal["no_answer", "rate_limited", "bad_answer"]


@dataclass(frozen=True)
class SourceProgress:
    """How far the search got with one source. It holds only codes and numbers."""

    source: str
    state: SourceState = "pending"
    # Why the source failed, or `None`.
    failure: SourceFailure | None = None
    countries_done: int = 0
    countries_total: int = 0
    # The source has offers that were not read.
    more_left: bool = False
    # How many place names matched no country or region.
    unknown_places: int = 0
    # How many entries had no title, id or page link.
    skipped: int = 0
    # The steps of this reading that are finished: "worldwide", "any" (no place) and
    # country codes.
    done_steps: tuple[str, ...] = ()
    # When this reading of the source started. It can be older than the search.
    since: datetime | None = None
    # When the source was read to its end.
    done_at: datetime | None = None
    # The source asked not to be asked again before this time.
    retry_at: datetime | None = None


@dataclass(frozen=True)
class SearchCounts:
    """What the search found, by what the offer list of the profile does with it."""

    new: int = 0
    already_listed: int = 0
    excluded_by_title: int = 0
    excluded_by_rules: int = 0

    @property
    def read(self) -> int:
        return self.new + self.already_listed + self.excluded_by_title + self.excluded_by_rules


@dataclass(frozen=True)
class SearchRun:
    """One search of one search profile. `finished_at` is `None` only while it runs."""

    id: UUID
    profile_id: UUID
    profile_version: int
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None
    # In the order in which they are asked.
    sources: tuple[SourceProgress, ...]
    counts: SearchCounts = SearchCounts()

    @property
    def incomplete(self) -> bool:
        """The search ended without reading everything."""
        if self.status == "running":
            return False
        return self.status != "completed" or any(source.state != "done" for source in self.sources)
