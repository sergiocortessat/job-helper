"""The rules a search profile must meet, one test per rule and per error."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from job_helper.domain.countries import COUNTRY_CODES
from job_helper.domain.profiles.rules import REGIONS, check_search_profile
from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.shared.errors import InvalidSearchProfileError

NOW = datetime(2026, 12, 30, 9, tzinfo=UTC)
EMPTY_FILTERS = Filters(
    excluded_title_words=(),
    excluded_description_words=(),
    excluded_technologies=(),
    excluded_seniority=(),
    excluded_companies=(),
    excluded_sectors=(),
    excluded_contract_types=(),
    accepted_languages=("en",),
    workplace=("remote",),
    max_offer_age_days=None,
)


def profile(**changes) -> SearchProfile:
    base = SearchProfile(
        id=uuid4(),
        name="Backend",
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=uuid4(),
        work_country="ES",
        job_titles=(JobTitle("Backend developer", ("Backend engineer",)),),
        filters=EMPTY_FILTERS,
        search_areas=SearchAreas(worldwide=False, regions=("europe",), countries=()),
        looking_for="Remote Python jobs",
    )
    return replace(base, **changes)


def filters(**changes) -> Filters:
    return replace(EMPTY_FILTERS, **changes)


def problems_of(candidate: SearchProfile) -> list[tuple[str | None, str]]:
    with pytest.raises(InvalidSearchProfileError) as caught:
        check_search_profile(candidate)
    return [(detail.field, detail.message) for detail in caught.value.details]


def test_a_valid_profile_passes_with_its_texts_trimmed():
    checked = check_search_profile(
        profile(
            name="  Backend  ",
            job_titles=(JobTitle("  Backend developer ", (" Backend engineer",)),),
            looking_for=" Remote \n Python ",
        )
    )

    assert checked.name == "Backend"
    assert checked.job_titles == (JobTitle("Backend developer", ("Backend engineer",)),)
    assert checked.looking_for == "Remote \n Python"


def test_a_profile_needs_at_least_one_job_title():
    assert problems_of(profile(job_titles=())) == [
        ("job_titles", "it needs at least one job title")
    ]


@pytest.mark.parametrize(
    ("candidate", "field"),
    [
        (profile(name=""), "name"),
        (profile(name="   "), "name"),
        (profile(job_titles=(JobTitle("", ()),)), "job_titles.0.title"),
        (profile(job_titles=(JobTitle("Dev", ("  ",)),)), "job_titles.0.synonyms.0"),
        (profile(filters=filters(excluded_title_words=("",))), "filters.excluded_title_words.0"),
        (
            profile(filters=filters(excluded_contract_types=("",))),
            "filters.excluded_contract_types.0",
        ),
    ],
)
def test_a_blank_text_is_rejected(candidate, field):
    assert problems_of(candidate) == [(field, "it cannot be empty")]


@pytest.mark.parametrize("code", ["UK", "es", "ESP", ""])
def test_the_work_country_must_be_an_assigned_code(code):
    assert problems_of(profile(work_country=code)) == [("work_country", "unknown code")]


def test_an_unknown_language_code_is_rejected():
    assert problems_of(profile(filters=filters(accepted_languages=("xx",)))) == [
        ("filters.accepted_languages.0", "unknown code")
    ]


def test_an_unknown_workplace_is_rejected_and_the_synonym_too():
    assert problems_of(profile(filters=filters(workplace=("remoto",)))) == [
        ("filters.workplace.0", "unknown code")
    ]


def test_an_unknown_region_is_rejected():
    areas = SearchAreas(worldwide=False, regions=("mars",), countries=())

    assert problems_of(profile(search_areas=areas)) == [("search_areas.regions.0", "unknown code")]


def test_an_unknown_country_is_rejected():
    areas = SearchAreas(worldwide=False, regions=(), countries=("UK",))

    assert problems_of(profile(search_areas=areas)) == [
        ("search_areas.countries.0", "unknown code")
    ]


def test_a_search_must_cover_something():
    areas = SearchAreas(worldwide=False, regions=(), countries=())

    assert problems_of(profile(search_areas=areas)) == [
        ("search_areas", "choose worldwide, a region or a country")
    ]


@pytest.mark.parametrize(
    ("areas", "field"),
    [
        (SearchAreas(True, ("europe",), ()), "search_areas.regions"),
        (SearchAreas(True, (), ("PL",)), "search_areas.countries"),
    ],
)
def test_worldwide_leaves_regions_and_countries_empty(areas, field):
    assert problems_of(profile(search_areas=areas)) == [(field, "leave it empty when worldwide")]


@pytest.mark.parametrize(
    "areas",
    [SearchAreas(True, (), ()), SearchAreas(False, (), ("PL",)), SearchAreas(False, ("asia",), ())],
)
def test_a_valid_search_area_passes(areas):
    check_search_profile(profile(search_areas=areas))


@pytest.mark.parametrize(("days", "valid"), [(0, False), (-3, False), (1, True), (None, True)])
def test_the_offer_age_is_one_day_or_more_or_no_limit(days, valid):
    candidate = profile(filters=filters(max_offer_age_days=days))

    if valid:
        check_search_profile(candidate)
    else:
        assert problems_of(candidate) == [("filters.max_offer_age_days", "it must be 1 or more")]


def test_every_problem_is_reported_in_one_error():
    candidate = profile(name="", work_country="UK", job_titles=())

    assert problems_of(candidate) == [
        ("job_titles", "it needs at least one job title"),
        ("name", "it cannot be empty"),
        ("work_country", "unknown code"),
    ]


def test_the_details_never_repeat_the_data_sent():
    candidate = profile(
        name="",
        work_country="SECRET-CODE",
        filters=filters(excluded_companies=("SECRET-COMPANY",), workplace=("SECRET-PLACE",)),
    )
    with pytest.raises(InvalidSearchProfileError) as caught:
        check_search_profile(candidate)

    assert all(detail.value is None for detail in caught.value.details)
    assert "SECRET" not in str(caught.value)


def test_the_regions_are_the_seven_of_the_spec():
    assert REGIONS == (
        "europe",
        "africa",
        "asia",
        "middle_east",
        "north_america",
        "latin_america",
        "oceania",
    )


def test_the_country_codes_are_the_assigned_ones():
    assert {"ES", "PL", "GB"} <= COUNTRY_CODES
    assert "UK" not in COUNTRY_CODES
    assert all(len(code) == 2 and code.isupper() for code in COUNTRY_CODES)


def test_a_profile_without_a_work_country_passes():
    checked = check_search_profile(profile(work_country=None))

    assert checked.work_country is None
