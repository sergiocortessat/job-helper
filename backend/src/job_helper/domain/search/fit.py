"""How the places of an offer fit a search profile. In a rank, lower is better."""

from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.search.location import covered_countries


def fit_rank(
    worldwide: bool,
    regions: tuple[str, ...],
    countries: tuple[str, ...],
    work_country: str | None,
    areas: SearchAreas,
) -> int:
    """The rank of some places, to put the copies of an offer in order.

    With a country of work: the places that include it, then worldwide, then the rest.
    Without one: each country chosen by hand, in its saved order, then any chosen region,
    then worldwide, then the rest.
    """
    places = covered_countries(regions, countries)
    if work_country is not None:
        if work_country in places:
            return 0
        return 1 if worldwide else 2

    for position, country in enumerate(areas.countries):
        if country in places:
            return position
    after_countries = len(areas.countries)
    if places & covered_countries(areas.regions, ()):
        return after_countries
    if worldwide:
        return after_countries + 1
    return after_countries + 2


def order_countries(
    countries: tuple[str, ...], work_country: str | None, areas: SearchAreas
) -> tuple[str, ...]:
    """The countries as a profile reads them.

    The country of work first, then the countries chosen by hand in their saved order, then
    the rest by code.
    """
    first = (work_country, *areas.countries)

    def order(country: str) -> tuple[int, str]:
        position = first.index(country) if country in first else len(first)
        return position, country

    return tuple(sorted(countries, key=order))
