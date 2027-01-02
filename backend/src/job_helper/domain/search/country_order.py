"""The order in which a source that is asked country by country gets the countries."""

from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES

# Countries with many offers, asked before the rest of the chosen places.
_LARGE_MARKETS = ("DE", "GB", "FR", "ES", "PL", "NL", "IT", "US", "CA", "IN")


def country_order(areas: SearchAreas) -> tuple[str, ...]:
    """Each chosen country once, none left out. Searching the whole world has no countries.

    First the countries chosen by hand, then the large markets of the chosen regions and
    then the rest by country code.
    """
    if areas.worldwide:
        return ()
    region_countries = set().union(*(REGION_COUNTRIES[region] for region in areas.regions))
    large_markets = [country for country in _LARGE_MARKETS if country in region_countries]
    ordered = [*sorted(areas.countries), *large_markets, *sorted(region_countries)]
    return tuple(dict.fromkeys(ordered))
