"""The names of countries and regions in English and Spanish (RF-10, RF-14)."""

from job_helper.domain.countries import COUNTRY_CODES
from job_helper.domain.place_names import (
    COUNTRY_NAMES,
    REGION_NAMES,
    SPANISH_COUNTRY_NAMES,
    SPANISH_REGION_NAMES,
)
from job_helper.domain.regions import REGION_COUNTRIES


def test_every_country_has_an_english_and_a_spanish_name() -> None:
    assert set(COUNTRY_NAMES) == set(COUNTRY_CODES)
    assert set(SPANISH_COUNTRY_NAMES) == set(COUNTRY_CODES)
    assert all(SPANISH_COUNTRY_NAMES[code] for code in COUNTRY_CODES)


def test_every_region_has_an_english_and_a_spanish_name() -> None:
    english = {region for regions in REGION_NAMES.values() for region in regions}
    spanish = {region for regions in SPANISH_REGION_NAMES.values() for region in regions}
    assert english >= set(REGION_COUNTRIES)
    assert spanish >= set(REGION_COUNTRIES)


def test_the_spanish_region_names_are_the_ones_of_the_spec() -> None:
    assert set(SPANISH_REGION_NAMES) == {
        "Europa",
        "África",
        "Asia",
        "Oceanía",
        "Oriente Medio",
        "Norteamérica",
        "América del Norte",
        "Latinoamérica",
        "América Latina",
    }


def test_the_english_names_of_the_countries_are_the_ones_of_the_table() -> None:
    assert COUNTRY_NAMES["DE"] == ("Germany",)
    assert COUNTRY_NAMES["US"] == ("United States", "United States of America", "USA")
    assert SPANISH_COUNTRY_NAMES["DE"] == ("Alemania",)
    assert SPANISH_COUNTRY_NAMES["PL"] == ("Polonia",)
