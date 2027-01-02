"""Says how well the places of a copy of an offer fit a search profile. Lower is better."""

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
