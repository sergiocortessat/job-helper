"""The order in which a source that is asked country by country gets the countries."""

from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES

# Countries with many offers, asked before the rest of the chosen places.
_LARGE_MARKETS = ("DE", "GB", "FR", "ES", "PL", "NL", "IT", "US", "CA", "IN")
# Asked after the large markets, roughly by the size of the labour force. It is a coarse
# order, to reach the bigger job markets first, and not data to rely on.
_NEXT_MARKETS = tuple(
    (
        "CN ID BR RU PK BD JP NG MX VN PH TH TR EG KR IR ZA CO AR UA MY SA AU MA RO PE CZ SE "
        "PT CH BY HU BE GR AT IL AE RS BG DK NO FI SK IE NZ SG HR LT BA AL SI MD LV MK EE CY"
    ).split()
)


def country_order(areas: SearchAreas) -> tuple[str, ...]:
    """Each chosen country once, none left out. Searching the whole world has no countries.

    First the countries chosen by hand, then the markets of the chosen regions by their size
    and then the rest by country code.
    """
    if areas.worldwide:
        return ()
    region_countries = set().union(*(REGION_COUNTRIES[region] for region in areas.regions))
    markets = [
        country for country in (*_LARGE_MARKETS, *_NEXT_MARKETS) if country in region_countries
    ]
    ordered = [*sorted(areas.countries), *markets, *sorted(region_countries)]
    return tuple(dict.fromkeys(ordered))
