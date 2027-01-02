"""Use case: save the offers of one answer of a source, in one transaction."""

from collections.abc import Callable
from datetime import date, datetime
from uuid import UUID

from job_helper.application.ports import OfferBatchWriter, OfferStore
from job_helper.domain.offers.offer import FoundOffer, Offer
from job_helper.domain.profiles.search_profile import SearchProfile
from job_helper.domain.search.duplicates import (
    JoinedOffer,
    join_duplicates,
    join_saved_offer,
    new_offer,
)
from job_helper.domain.search.evaluation import build_evaluation, evaluate_offer
from job_helper.domain.search.tally import Tally, is_listed


def save_found_offers(
    offers: OfferStore,
    profile: SearchProfile,
    found_offers: tuple[FoundOffer, ...],
    *,
    tally: Tally,
    new_id: Callable[[], UUID],
    now: Callable[[], datetime],
) -> bool:
    """Join the copies, check them with the rules, save them and count them in `tally`.

    Return `False`, saving nothing, if the profile was deleted.
    """
    at = now()
    with offers.open_batch() as writer:
        if not writer.lock_profile(profile.id):
            return False
        for found in join_duplicates(found_offers):
            saved = writer.find_copy(found)
            if saved is None:
                _save_new(writer, profile, found, tally=tally, offer_id=new_id(), at=at)
            else:
                _save_again(writer, profile, found, saved=saved, tally=tally, today=at.date())
    return True


def _save_new(
    writer: OfferBatchWriter,
    profile: SearchProfile,
    found: JoinedOffer,
    *,
    tally: Tally,
    offer_id: UUID,
    at: datetime,
) -> None:
    """An offer left out by its title is counted and not saved."""
    verdict = evaluate_offer(found.offer, profile, today=at.date())
    if verdict.excluded_rule == "title_not_matched":
        tally.record_not_saved(found)
        return
    offer = new_offer(found, offer_id=offer_id, added_at=at)
    writer.add(offer)
    writer.save_evaluation(build_evaluation(offer.id, profile.id, verdict))
    tally.record_saved(
        offer.id,
        found,
        listed_before=False,
        listed_now=is_listed(offer, verdict.passed, today=at.date()),
        by_title=False,
    )


def _save_again(
    writer: OfferBatchWriter,
    profile: SearchProfile,
    found: JoinedOffer,
    *,
    saved: Offer,
    tally: Tally,
    today: date,
) -> None:
    """A saved offer gains what was found and is checked again."""
    listed_before = is_listed(saved, writer.passed(saved.id, profile.id), today=today)
    joined = join_saved_offer(saved, found)
    verdict = evaluate_offer(joined, profile, today=today)
    writer.save_joined(joined)
    writer.save_evaluation(build_evaluation(joined.id, profile.id, verdict))
    tally.record_saved(
        joined.id,
        found,
        listed_before=listed_before,
        listed_now=is_listed(joined, verdict.passed, today=today),
        by_title=verdict.excluded_rule == "title_not_matched",
    )
