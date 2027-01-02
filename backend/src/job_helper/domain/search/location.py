"""Says whether the places of an offer work for a search profile."""

from collections.abc import Iterable

from job_helper.domain.offers.offer import FoundOffer, Offer
from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.domain.regions import REGION_COUNTRIES
from job_helper.domain.search.location_phrases import text_says_no
from job_helper.domain.search.verdict import Verdict

# The workplaces that need the person to go there.
_IN_PERSON = ("hybrid", "on_site")


def check_location(
    offer: FoundOffer | Offer, *, work_country: str | None, areas: SearchAreas
) -> Verdict:
    """The location rule. An offer with an unknown workplace is treated as remote."""
    if offer.workplace in _IN_PERSON:
        return _check_in_person(offer, areas)
    if work_country is None:
        return _check_remote_without_country(offer, areas)
    return _check_remote(offer, work_country)


def _check_in_person(offer: FoundOffer | Offer, areas: SearchAreas) -> Verdict:
    if offer.worldwide:
        return Verdict()
    offer_countries = covered_countries(offer.regions, offer.countries)
    if not offer_countries:
        return Verdict(notices=("location_unknown",))
    if areas.worldwide or offer_countries & covered_countries(areas.regions, areas.countries):
        return Verdict()
    return Verdict(excluded_rule="outside_search_areas")


def _check_remote_without_country(offer: FoundOffer | Offer, areas: SearchAreas) -> Verdict:
    offer_countries = covered_countries(offer.regions, offer.countries)
    if offer.worldwide or areas.worldwide or not offer_countries:
        return Verdict()
    if offer_countries & covered_countries(areas.regions, areas.countries):
        return Verdict()
    return Verdict(excluded_rule="outside_search_areas")


def _check_remote(offer: FoundOffer | Offer, work_country: str) -> Verdict:
    offer_countries = covered_countries(offer.regions, offer.countries)
    says_no = text_says_no(offer.title, offer.description, work_country)
    is_elsewhere = (
        not offer.worldwide and bool(offer_countries) and work_country not in offer_countries
    )
    if is_elsewhere:
        if says_no:
            return Verdict(excluded_rule="hiring_excludes_country")
        return Verdict(notices=("location_check_hiring",))
    if says_no:
        return Verdict(notices=("location_text_restricts",))
    return Verdict()


def covered_countries(regions: Iterable[str], countries: Iterable[str]) -> set[str]:
    """The countries, with those of every region."""
    return set(countries).union(*(REGION_COUNTRIES[region] for region in regions))
