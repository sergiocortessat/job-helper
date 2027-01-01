"""Rules about what a search profile may hold.

A detail names the field and never repeats its value, which is personal data.
"""

from collections.abc import Collection, Iterator
from dataclasses import replace

from job_helper.domain.countries import COUNTRY_CODES
from job_helper.domain.languages import LANGUAGE_CODES
from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.domain.workplace import WORKPLACES
from job_helper.shared.errors import ErrorDetail, InvalidSearchProfileError

REGIONS: tuple[str, ...] = (
    "europe",
    "africa",
    "asia",
    "middle_east",
    "north_america",
    "latin_america",
    "oceania",
)


def check_search_profile(profile: SearchProfile) -> SearchProfile:
    """Return the profile with its texts trimmed, or raise with every problem it has."""
    trimmed = _trimmed(profile)
    problems = [
        *_blank_texts(trimmed),
        *_unknown_codes(trimmed),
        *_wrong_areas(trimmed.search_areas),
        *_wrong_age(trimmed.filters),
    ]
    if problems:
        raise InvalidSearchProfileError(problems)
    return trimmed


def _trimmed(profile: SearchProfile) -> SearchProfile:
    def strip(texts: tuple[str, ...]) -> tuple[str, ...]:
        return tuple(text.strip() for text in texts)

    filters = profile.filters
    return replace(
        profile,
        name=profile.name.strip(),
        job_titles=tuple(
            JobTitle(job.title.strip(), strip(job.synonyms)) for job in profile.job_titles
        ),
        filters=replace(
            filters,
            excluded_title_words=strip(filters.excluded_title_words),
            excluded_description_words=strip(filters.excluded_description_words),
            excluded_technologies=strip(filters.excluded_technologies),
            excluded_seniority=strip(filters.excluded_seniority),
            excluded_companies=strip(filters.excluded_companies),
            excluded_sectors=strip(filters.excluded_sectors),
            excluded_contract_types=strip(filters.excluded_contract_types),
        ),
        looking_for=profile.looking_for.strip(),
    )


def _texts(profile: SearchProfile) -> Iterator[tuple[str, str]]:
    """Every text that cannot be blank, with its field path."""
    yield "name", profile.name
    for i, job in enumerate(profile.job_titles):
        yield f"job_titles.{i}.title", job.title
        for j, synonym in enumerate(job.synonyms):
            yield f"job_titles.{i}.synonyms.{j}", synonym
    filters = profile.filters
    for field, texts in (
        ("excluded_title_words", filters.excluded_title_words),
        ("excluded_description_words", filters.excluded_description_words),
        ("excluded_technologies", filters.excluded_technologies),
        ("excluded_seniority", filters.excluded_seniority),
        ("excluded_companies", filters.excluded_companies),
        ("excluded_sectors", filters.excluded_sectors),
        ("excluded_contract_types", filters.excluded_contract_types),
    ):
        for i, text in enumerate(texts):
            yield f"filters.{field}.{i}", text


def _blank_texts(profile: SearchProfile) -> Iterator[ErrorDetail]:
    if not profile.job_titles:
        yield ErrorDetail(field="job_titles", message="it needs at least one job title")
    for field, text in _texts(profile):
        if not text:
            yield ErrorDetail(field=field, message="it cannot be empty")


def _unknown(field: str, codes: tuple[str, ...], known: Collection[str]) -> Iterator[ErrorDetail]:
    for i, code in enumerate(codes):
        if code not in known:
            yield ErrorDetail(field=f"{field}.{i}", message="unknown code")


def _unknown_codes(profile: SearchProfile) -> Iterator[ErrorDetail]:
    if profile.work_country is not None and profile.work_country not in COUNTRY_CODES:
        yield ErrorDetail(field="work_country", message="unknown code")
    filters, areas = profile.filters, profile.search_areas
    yield from _unknown("filters.accepted_languages", filters.accepted_languages, LANGUAGE_CODES)
    yield from _unknown("filters.workplace", filters.workplace, WORKPLACES)
    yield from _unknown("search_areas.regions", areas.regions, REGIONS)
    yield from _unknown("search_areas.countries", areas.countries, COUNTRY_CODES)


def _wrong_areas(areas: SearchAreas) -> Iterator[ErrorDetail]:
    if not areas.worldwide:
        if not (areas.regions or areas.countries):
            yield ErrorDetail(
                field="search_areas", message="choose worldwide, a region or a country"
            )
        return
    for field, codes in (("regions", areas.regions), ("countries", areas.countries)):
        if codes:
            yield ErrorDetail(
                field=f"search_areas.{field}", message="leave it empty when worldwide"
            )


def _wrong_age(filters: Filters) -> Iterator[ErrorDetail]:
    days = filters.max_offer_age_days
    if days is not None and days < 1:
        yield ErrorDetail(field="filters.max_offer_age_days", message="it must be 1 or more")
