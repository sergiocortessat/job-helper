"""Says whether one offer stays in the results of a search profile."""

from datetime import date
from uuid import UUID

from job_helper.domain.offers.offer import Evaluation, FoundOffer, Offer
from job_helper.domain.offers.title_match import title_matches
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.domain.search.filters import check_filters
from job_helper.domain.search.location import check_location
from job_helper.domain.search.verdict import Verdict


def evaluate_offer(offer: FoundOffer | Offer, profile: SearchProfile, *, today: date) -> Verdict:
    """Check the title, then the filters, then the location. The first rule that fails wins."""
    if not title_matches(offer.title, profile.job_titles):
        return Verdict(excluded_rule="title_not_matched")

    filtered = check_filters(offer, profile.filters, today=today)
    if not filtered.passed:
        return filtered

    located = check_location(offer, work_country=profile.work_country, areas=profile.search_areas)
    if not located.passed:
        return located

    notices = [*filtered.notices, *located.notices]
    if offer.salary_min is None and offer.salary_max is None:
        notices.append("salary_not_stated")
    # Each notice once, in the same order.
    return Verdict(notices=tuple(dict.fromkeys(notices)))


def build_evaluation(offer_id: UUID, profile_id: UUID, verdict: Verdict) -> Evaluation:
    """The verdict of a saved offer, as it is kept."""
    return Evaluation(
        offer_id=offer_id,
        profile_id=profile_id,
        passed=verdict.passed,
        excluded_rule=verdict.excluded_rule,
        notices=verdict.notices,
    )
