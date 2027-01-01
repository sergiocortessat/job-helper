"""A search profile."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class JobTitle:
    """A job title to search for, with other ways of writing it."""

    title: str
    synonyms: tuple[str, ...]


@dataclass(frozen=True)
class Filters:
    """What narrows the offers. An empty field means no filter."""

    excluded_title_words: tuple[str, ...]
    excluded_description_words: tuple[str, ...]
    excluded_technologies: tuple[str, ...]
    excluded_seniority: tuple[str, ...]
    excluded_companies: tuple[str, ...]
    excluded_sectors: tuple[str, ...]
    excluded_contract_types: tuple[str, ...]
    accepted_languages: tuple[str, ...]
    workplace: tuple[str, ...]
    max_offer_age_days: int | None


@dataclass(frozen=True)
class SearchAreas:
    """Where to search: worldwide, or some regions and countries."""

    worldwide: bool
    regions: tuple[str, ...]
    countries: tuple[str, ...]


@dataclass(frozen=True)
class SearchProfile:
    """A saved search. `version` grows by one with each edit."""

    id: UUID
    name: str
    version: int
    created_at: datetime
    updated_at: datetime
    resume_id: UUID
    work_country: str | None
    job_titles: tuple[JobTitle, ...]
    filters: Filters
    search_areas: SearchAreas
    looking_for: str
