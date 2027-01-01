"""The countries of each region a search profile can choose (RF-07)."""

import pytest

from job_helper.domain.countries import COUNTRY_CODES
from job_helper.domain.profiles.rules import REGIONS
from job_helper.domain.regions import REGION_COUNTRIES


def test_every_region_of_a_profile_has_its_countries() -> None:
    assert set(REGION_COUNTRIES) == set(REGIONS)


def test_every_country_of_a_region_is_an_assigned_code() -> None:
    for region, countries in REGION_COUNTRIES.items():
        assert countries <= COUNTRY_CODES, region


def test_every_assigned_code_but_antarctica_is_in_some_region() -> None:
    covered = set().union(*REGION_COUNTRIES.values())
    assert COUNTRY_CODES - covered == {"AQ"}


@pytest.mark.parametrize("code", ["GB", "CH", "NO", "UA", "CY"])
def test_europe_has_the_differences_of_the_spec(code: str) -> None:
    assert code in REGION_COUNTRIES["europe"]


@pytest.mark.parametrize("code", ["AM", "AZ", "GE", "CY"])
def test_middle_east_leaves_out_the_caucasus_and_cyprus(code: str) -> None:
    assert code not in REGION_COUNTRIES["middle_east"]


@pytest.mark.parametrize("code", ["IR", "EG", "SA", "TR"])
def test_middle_east_has_iran_and_egypt(code: str) -> None:
    assert code in REGION_COUNTRIES["middle_east"]


def test_asia_has_taiwan() -> None:
    assert "TW" in REGION_COUNTRIES["asia"]
