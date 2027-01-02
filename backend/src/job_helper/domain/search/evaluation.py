"""Says whether one offer stays in the results of a search profile."""

from dataclasses import replace
from datetime import date
from uuid import UUID

from job_helper.domain.offers.offer import Evaluation, FoundOffer, Offer, OfferSource
from job_helper.domain.offers.title_match import title_matches
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.domain.search.filters import check_filters
from job_helper.domain.search.fit import fit_rank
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


def as_copy[T: (FoundOffer, Offer)](offer: T, source: OfferSource) -> T:
    """The offer as one of its links gives it. An unknown link is read as the offer itself."""
    details = source.details
    if details is None:
        return offer
    return replace(
        offer,
        worldwide=details.worldwide,
        regions=details.regions,
        countries=details.countries,
        description=details.description,
        closes_on=details.closes_on,
    )


def rank_copies(
    offer: Offer, profile: SearchProfile, *, today: date
) -> list[tuple[OfferSource, Verdict]]:
    """The links of a saved offer with their verdicts, the best copy for the profile first.

    Open before closed, passing before not passing, then by fit, known before unknown, and
    then by source and id.
    """
    ranked = []
    for source in offer.sources:
        copy = as_copy(offer, source)
        verdict = evaluate_offer(copy, profile, today=today)
        closed = copy.closes_on is not None and copy.closes_on < today
        details = source.details
        # The places of an unknown link are not known, so they fit like no place at all.
        fit = fit_rank(
            details is not None and details.worldwide,
            details.regions if details is not None else (),
            details.countries if details is not None else (),
            profile.work_country,
            profile.search_areas,
        )
        order = (
            closed,
            not verdict.passed,
            fit,
            details is None,
            source.source,
            source.external_id,
        )
        ranked.append((order, source, verdict))
    ranked.sort(key=lambda item: item[0])
    return [(source, verdict) for _, source, verdict in ranked]


def evaluate_saved_offer(offer: Offer, profile: SearchProfile, *, today: date) -> Verdict:
    """Check every copy of the offer. It passes if one open copy passes, or, with all of
    them closed, if any does.

    The verdict is the one of the first copy in the order of `rank_copies`.
    """
    _, verdict = rank_copies(offer, profile, today=today)[0]
    return verdict


def build_evaluation(offer_id: UUID, profile_id: UUID, verdict: Verdict) -> Evaluation:
    """The verdict of a saved offer, as it is kept."""
    return Evaluation(
        offer_id=offer_id,
        profile_id=profile_id,
        passed=verdict.passed,
        excluded_rule=verdict.excluded_rule,
        notices=verdict.notices,
    )
