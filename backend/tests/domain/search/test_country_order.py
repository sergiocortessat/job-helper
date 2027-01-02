"""The order of the countries of a source asked country by country."""

from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES
from job_helper.domain.search.country_order import country_order


def test_the_whole_world_has_no_countries_to_ask() -> None:
    assert country_order(SearchAreas(worldwide=True, regions=(), countries=("ES",))) == ()


# The order of the large markets after the ones above, by size of the labour force (RF-15).
_NEXT_MARKETS = (
    "CN ID BR RU PK BD JP NG MX VN PH TH TR EG KR IR ZA CO AR UA MY SA AU MA RO PE CZ SE "
    "PT CH BY HU BE GR AT IL AE RS BG DK NO FI SK IE NZ SG HR LT BA AL SI MD LV MK EE CY"
).split()


def test_chosen_countries_come_first_then_large_markets_then_the_rest() -> None:
    areas = SearchAreas(worldwide=False, regions=("europe",), countries=("PT", "ES"))
    order = country_order(areas)
    assert order[:2] == ("ES", "PT")
    large = [code for code in order[2:] if code in ("DE", "GB", "FR", "ES", "PL", "NL", "IT")]
    assert order[2 : 2 + len(large)] == tuple(large)
    europe = REGION_COUNTRIES["europe"]
    by_size = tuple(
        code for code in _NEXT_MARKETS if code in europe and code not in ("PT", "ES", *large)
    )
    rest = tuple(sorted(europe - {"PT", "ES", *large, *by_size}))
    assert order[2 + len(large) :] == by_size + rest


def test_each_country_appears_once_even_when_chosen_and_in_a_region() -> None:
    areas = SearchAreas(worldwide=False, regions=("europe",), countries=("DE", "DE", "ES"))
    order = country_order(areas)
    assert len(order) == len(set(order))
    assert set(order) == set(REGION_COUNTRIES["europe"]) | {"DE", "ES"}


def test_no_country_is_left_out() -> None:
    areas = SearchAreas(worldwide=False, regions=("europe",), countries=())
    assert set(country_order(areas)) == set(REGION_COUNTRIES["europe"])
