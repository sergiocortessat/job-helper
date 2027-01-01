"""A search profile as it enters and leaves the use cases, without domain types."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from job_helper.domain.languages import LANGUAGE_CODES
from job_helper.domain.profiles.rules import REGIONS
from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.domain.workplace import WORKPLACES

# The accepted codes, for the presentation, which cannot import the domain.
LANGUAGE_CHOICES: tuple[str, ...] = tuple(sorted(LANGUAGE_CODES))
REGION_CHOICES = REGIONS
WORKPLACE_CHOICES = WORKPLACES


@dataclass(frozen=True)
class JobTitleContent:
    """A job title with its synonyms."""

    title: str
    synonyms: tuple[str, ...] = ()


@dataclass(frozen=True)
class FiltersContent:
    """The filters. An empty field means no filter."""

    excluded_title_words: tuple[str, ...] = ()
    excluded_description_words: tuple[str, ...] = ()
    excluded_technologies: tuple[str, ...] = ()
    excluded_seniority: tuple[str, ...] = ()
    excluded_companies: tuple[str, ...] = ()
    excluded_sectors: tuple[str, ...] = ()
    excluded_contract_types: tuple[str, ...] = ()
    accepted_languages: tuple[str, ...] = ()
    workplace: tuple[str, ...] = ()
    max_offer_age_days: int | None = None


@dataclass(frozen=True)
class SearchAreasContent:
    """Where to search."""

    worldwide: bool = False
    regions: tuple[str, ...] = ()
    countries: tuple[str, ...] = ()


DEFAULT_SEARCH_AREAS = SearchAreasContent(regions=("europe",))


@dataclass(frozen=True)
class SearchProfileContent:
    """Everything a search profile says, apart from its name."""

    resume_id: UUID
    work_country: str | None
    job_titles: tuple[JobTitleContent, ...]
    filters: FiltersContent = FiltersContent()
    search_areas: SearchAreasContent = DEFAULT_SEARCH_AREAS
    looking_for: str = ""


@dataclass(frozen=True)
class SavedSearchProfile:
    """A saved search profile with its content."""

    id: UUID
    name: str
    version: int
    created_at: datetime
    updated_at: datetime
    content: SearchProfileContent


@dataclass(frozen=True)
class SearchProfileSummary:
    """A saved search profile in a list, without its content."""

    id: UUID
    name: str
    version: int
    updated_at: datetime
    resume_id: UUID


def to_search_profile(
    content: SearchProfileContent,
    *,
    profile_id: UUID,
    name: str,
    version: int,
    created_at: datetime,
    updated_at: datetime,
) -> SearchProfile:
    """Translate the content to the domain."""
    filters, areas = content.filters, content.search_areas
    return SearchProfile(
        id=profile_id,
        name=name,
        version=version,
        created_at=created_at,
        updated_at=updated_at,
        resume_id=content.resume_id,
        work_country=content.work_country,
        job_titles=tuple(JobTitle(job.title, job.synonyms) for job in content.job_titles),
        filters=Filters(
            excluded_title_words=filters.excluded_title_words,
            excluded_description_words=filters.excluded_description_words,
            excluded_technologies=filters.excluded_technologies,
            excluded_seniority=filters.excluded_seniority,
            excluded_companies=filters.excluded_companies,
            excluded_sectors=filters.excluded_sectors,
            excluded_contract_types=filters.excluded_contract_types,
            accepted_languages=filters.accepted_languages,
            workplace=filters.workplace,
            max_offer_age_days=filters.max_offer_age_days,
        ),
        search_areas=SearchAreas(areas.worldwide, areas.regions, areas.countries),
        looking_for=content.looking_for,
    )


def to_saved_search_profile(profile: SearchProfile) -> SavedSearchProfile:
    """Translate a saved search profile from the domain."""
    filters, areas = profile.filters, profile.search_areas
    return SavedSearchProfile(
        id=profile.id,
        name=profile.name,
        version=profile.version,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
        content=SearchProfileContent(
            resume_id=profile.resume_id,
            work_country=profile.work_country,
            job_titles=tuple(
                JobTitleContent(job.title, job.synonyms) for job in profile.job_titles
            ),
            filters=FiltersContent(
                excluded_title_words=filters.excluded_title_words,
                excluded_description_words=filters.excluded_description_words,
                excluded_technologies=filters.excluded_technologies,
                excluded_seniority=filters.excluded_seniority,
                excluded_companies=filters.excluded_companies,
                excluded_sectors=filters.excluded_sectors,
                excluded_contract_types=filters.excluded_contract_types,
                accepted_languages=filters.accepted_languages,
                workplace=filters.workplace,
                max_offer_age_days=filters.max_offer_age_days,
            ),
            search_areas=SearchAreasContent(areas.worldwide, areas.regions, areas.countries),
            looking_for=profile.looking_for,
        ),
    )
