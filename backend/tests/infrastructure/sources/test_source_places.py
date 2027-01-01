"""Place names to region and country codes (RF-09, CB-03)."""

import pytest

from job_helper.domain.countries import COUNTRY_CODES
from job_helper.infrastructure.sources import places
from job_helper.infrastructure.sources.places import read_places

HIMALAYAS_NAMES = [
    "Bonaire, Sint Eustatius and Saba",
    "Cabo Verde",
    "Congo",
    "Congo, The Democratic Republic of the",
    "Côte d'Ivoire",
    "Czechia",
    "Eswatini",
    "Falkland Islands (Malvinas)",
    "Holy See (Vatican City State)",
    "Palestine, State of",
    "Saint Martin (French part)",
    "Sint Maarten (Dutch part)",
    "Syrian Arab Republic",
    "Virgin Islands, British",
    "Virgin Islands, U.S.",
    "North Macedonia",
    "South Korea",
    "Vietnam",
]


def test_every_assigned_code_has_a_name() -> None:
    assert set(places._COUNTRY_NAMES) == set(COUNTRY_CODES)


def test_no_name_belongs_to_two_codes() -> None:
    names = [name for names in places._COUNTRY_NAMES.values() for name in names]
    keys = [places._key(name) for name in names]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize("name", HIMALAYAS_NAMES)
def test_himalayas_names_resolve_to_a_country(name: str) -> None:
    result = read_places([name])
    assert result.countries, name
    assert result.unknown == ()


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("Spain", "ES"),
        ("united kingdom", "GB"),
        ("UK", "GB"),
        ("USA", "US"),
        ("UAE", "AE"),
        ("Turkiye", "TR"),
        ("Turkey", "TR"),
    ],
)
def test_common_names_give_the_code(name: str, code: str) -> None:
    assert read_places([name]).countries == (code,)


def test_region_names_give_regions() -> None:
    assert read_places(["Europe"]).regions == ("europe",)
    assert read_places(["EMEA"]).regions == ("africa", "europe", "middle_east")
    assert read_places(["APAC"]).regions == ("asia", "oceania")


def test_anywhere_is_the_whole_world() -> None:
    result = read_places(["Anywhere"])
    assert result.worldwide
    assert result.regions == ()
    assert result.countries == ()


def test_no_names_is_not_the_whole_world() -> None:
    result = read_places([])
    assert not result.worldwide


def test_unknown_place_is_reported_and_never_the_whole_world() -> None:
    result = read_places(["Atlantis"])
    assert not result.worldwide
    assert result.countries == ()
    assert result.unknown == ("Atlantis",)


def test_kosovo_has_no_code_and_stays_unknown() -> None:
    result = read_places(["Kosovo"])
    assert not result.worldwide
    assert result.unknown == ("Kosovo",)


def test_unknown_name_is_cut_at_one_hundred_characters() -> None:
    result = read_places(["x" * 150])
    assert result.unknown == ("x" * 100,)


def test_known_and_unknown_places_keep_the_known_ones() -> None:
    result = read_places(["Spain", "Atlantis", "Spain", "Europe"])
    assert result.countries == ("ES",)
    assert result.regions == ("europe",)
    assert result.unknown == ("Atlantis",)
