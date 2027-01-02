"""Use case: check the new offers of a search profile again, as the profile is now."""

from datetime import date

from job_helper.application.ports import OfferStore
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.domain.search.evaluation import build_evaluation, evaluate_saved_offer


def recheck_offers(offers: OfferStore, profile: SearchProfile, *, today: date) -> None:
    """Save what the rules say today about each new offer already checked for the profile.

    Marked offers are not checked: they stay listed whatever the rules say.
    """
    with offers.open_batch() as writer:
        if not writer.lock_profile(profile.id):
            return
        for offer in writer.load_new_offers(profile.id):
            verdict = evaluate_saved_offer(offer, profile, today=today)
            writer.save_evaluation(build_evaluation(offer.id, profile.id, verdict))
