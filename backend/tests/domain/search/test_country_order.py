"""The order of the countries of a source asked country by country."""

from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES
from job_helper.domain.search.country_order import country_order


def test_the_whole_world_has_no_countries_to_ask() -> None:
    assert country_order(SearchAreas(worldwide=True, regions=(), countries=("ES",))) == ()


def test_chosen_countries_come_first_then_large_markets_then_the_rest() -> None:
    areas = SearchAreas(worldwide=False, regions=("europe",), countries=("PT", "ES"))
    order = country_order(areas)
    assert order[:2] == ("ES", "PT")
    large = [code for code in order[2:] if code in ("DE", "GB", "FR", "ES", "PL", "NL", "IT")]
    assert order[2 : 2 + len(large)] == tuple(large)
    assert order[2 + len(large) :] == tuple(
        sorted(
            code
            for code in REGION_COUNTRIES["europe"]
            if code not in ("PT", "ES") and code not in large
        )
    )


def test_each_country_appears_once_even_when_chosen_and_in_a_region() -> None:
    areas = SearchAreas(worldwide=False, regions=("europe",), countries=("DE", "DE", "ES"))
    order = country_order(areas)
    assert len(order) == len(set(order))
    assert set(order) == set(REGION_COUNTRIES["europe"]) | {"DE", "ES"}


def test_no_country_is_left_out() -> None:
    areas = SearchAreas(worldwide=False, regions=("europe",), countries=())
    assert set(country_order(areas)) == set(REGION_COUNTRIES["europe"])
