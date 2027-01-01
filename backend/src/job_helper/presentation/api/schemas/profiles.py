"""Requests and responses of the search profile routes.

A new profile may leave fields out, so the `New...` shapes have defaults. An edited profile
and a response are complete, so their shapes have none. The rules about the content belong
to the domain: these shapes check types and the length of the name.
"""

from dataclasses import asdict
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from job_helper.application.profiles.profile_content import (
    DEFAULT_SEARCH_AREAS,
    LANGUAGE_CHOICES,
    REGION_CHOICES,
    WORKPLACE_CHOICES,
    FiltersContent,
    JobTitleContent,
    SavedSearchProfile,
    SearchAreasContent,
    SearchProfileContent,
)
from job_helper.presentation.api.schemas.text import FreeText


def _codes(codes: tuple[str, ...]) -> str:
    return ", ".join(f"`{code}`" for code in codes)


_COUNTRY = "ISO 3166-1 alpha-2 code in capitals, such as `ES`"

ProfileName = Annotated[
    FreeText, Field(min_length=1, max_length=100, description="Your name for this search")
]
ResumeId = Annotated[UUID, Field(description="The saved CV that offers are compared with")]
WorkCountry = Annotated[
    FreeText | None, Field(description=f"Where you work from: {_COUNTRY}, or `null`")
]
Title = Annotated[FreeText, Field(description="A job title to search for")]
Synonyms = Annotated[list[FreeText], Field(description="Other ways of writing the title")]
Texts = list[FreeText]
Languages = Annotated[list[FreeText], Field(description=f"Any of {_codes(LANGUAGE_CHOICES)}")]
Workplaces = Annotated[list[FreeText], Field(description=f"Any of {_codes(WORKPLACE_CHOICES)}")]
MaxAge = Annotated[int | None, Field(description="1 or more days, or `null` for no limit")]
Worldwide = Annotated[bool, Field(description="If true, leave regions and countries empty")]
Regions = Annotated[list[FreeText], Field(description=f"Any of {_codes(REGION_CHOICES)}")]
Countries = Annotated[list[FreeText], Field(description=f"Each one an {_COUNTRY}")]
LookingFor = Annotated[FreeText, Field(description="What you are looking for, in your words")]


class _Body(BaseModel):
    """Unknown fields are errors: a typing mistake must not change the search."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)


class JobTitleBody(_Body):
    """A job title, complete."""

    title: Title
    synonyms: Synonyms


class FiltersBody(_Body):
    """Every filter. An empty one means no filter."""

    excluded_title_words: Texts
    excluded_description_words: Texts
    excluded_technologies: Texts
    excluded_seniority: Texts
    excluded_companies: Texts
    excluded_sectors: Texts
    excluded_contract_types: Texts
    accepted_languages: Languages
    workplace: Workplaces
    max_offer_age_days: MaxAge


class SearchAreasBody(_Body):
    """Where to search, complete."""

    worldwide: Worldwide
    regions: Regions
    countries: Countries


class NewJobTitleBody(_Body):
    """A job title of a new profile."""

    title: Title
    synonyms: Synonyms = []


class NewFiltersBody(_Body):
    """The filters of a new profile. Leave out the ones you do not need."""

    excluded_title_words: Texts = []
    excluded_description_words: Texts = []
    excluded_technologies: Texts = []
    excluded_seniority: Texts = []
    excluded_companies: Texts = []
    excluded_sectors: Texts = []
    excluded_contract_types: Texts = []
    accepted_languages: Languages = []
    workplace: Workplaces = []
    max_offer_age_days: MaxAge = None


class NewSearchAreasBody(_Body):
    """Where a new profile searches."""

    worldwide: Worldwide = False
    regions: Regions = []
    countries: Countries = []


class SaveSearchProfileRequest(_Body):
    """A new search profile."""

    name: ProfileName
    resume_id: ResumeId
    work_country: WorkCountry = None
    job_titles: list[NewJobTitleBody]
    filters: NewFiltersBody = NewFiltersBody()
    search_areas: NewSearchAreasBody = NewSearchAreasBody.model_validate(DEFAULT_SEARCH_AREAS)
    looking_for: LookingFor = ""

    def to_content(self) -> SearchProfileContent:
        """Translate the request for the use cases."""
        return _content(self)


class ReviseSearchProfileRequest(_Body):
    """An edited search profile, with every field: what is left out is an error."""

    version: int = Field(description="The version you read before editing")
    name: ProfileName
    resume_id: ResumeId
    work_country: WorkCountry
    job_titles: list[JobTitleBody]
    filters: FiltersBody
    search_areas: SearchAreasBody
    looking_for: LookingFor

    def to_content(self) -> SearchProfileContent:
        """Translate the request for the use cases."""
        return _content(self)


class SearchProfileResponse(BaseModel):
    """A saved search profile."""

    id: UUID
    name: str
    version: int
    created_at: datetime
    updated_at: datetime
    resume_id: UUID
    work_country: str | None
    job_titles: list[JobTitleBody]
    filters: FiltersBody
    search_areas: SearchAreasBody
    looking_for: str

    @classmethod
    def from_saved(cls, saved: SavedSearchProfile) -> "SearchProfileResponse":
        """Put the content next to the name and dates, as the requests have it."""
        return cls.model_validate(
            {
                "id": saved.id,
                "name": saved.name,
                "version": saved.version,
                "created_at": saved.created_at,
                "updated_at": saved.updated_at,
                **asdict(saved.content),
            }
        )


class SearchProfileSummaryResponse(BaseModel):
    """A saved search profile in the list."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    version: int
    updated_at: datetime
    resume_id: UUID


def _content(
    request: SaveSearchProfileRequest | ReviseSearchProfileRequest,
) -> SearchProfileContent:
    filters, areas = request.filters, request.search_areas
    return SearchProfileContent(
        resume_id=request.resume_id,
        work_country=request.work_country,
        job_titles=tuple(
            JobTitleContent(job.title, tuple(job.synonyms)) for job in request.job_titles
        ),
        filters=FiltersContent(
            excluded_title_words=tuple(filters.excluded_title_words),
            excluded_description_words=tuple(filters.excluded_description_words),
            excluded_technologies=tuple(filters.excluded_technologies),
            excluded_seniority=tuple(filters.excluded_seniority),
            excluded_companies=tuple(filters.excluded_companies),
            excluded_sectors=tuple(filters.excluded_sectors),
            excluded_contract_types=tuple(filters.excluded_contract_types),
            accepted_languages=tuple(filters.accepted_languages),
            workplace=tuple(filters.workplace),
            max_offer_age_days=filters.max_offer_age_days,
        ),
        search_areas=SearchAreasContent(
            areas.worldwide, tuple(areas.regions), tuple(areas.countries)
        ),
        looking_for=request.looking_for,
    )
