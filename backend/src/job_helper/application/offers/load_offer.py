"""Use case: read a saved offer, as it is or as one search profile sees it."""

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from job_helper.application.offers.offer_content import SavedOffer, to_saved_offer
from job_helper.application.ports import OfferStore, SearchProfileStore
from job_helper.domain.search.evaluation import as_copy, rank_copies
from job_helper.shared.errors import OfferNotFoundError, SearchProfileNotFoundError


def load_offer(
    offers: OfferStore,
    profiles: SearchProfileStore,
    offer_id: UUID,
    *,
    profile_id: UUID | None = None,
    now: Callable[[], datetime],
) -> SavedOffer:
    """Return the offer with its sources.

    With a profile, the best copy for it comes first and its text is the description.

    Raise `OfferNotFoundError` or `SearchProfileNotFoundError` if one of them is not there.
    """
    offer = offers.load(offer_id)
    if offer is None:
        raise OfferNotFoundError()
    # `now` is in UTC, so a closing date is compared with the day in UTC.
    today = now().date()
    if profile_id is None:
        return to_saved_offer(offer, today=today)

    profile = profiles.load(profile_id)
    if profile is None:
        raise SearchProfileNotFoundError()
    ranked = rank_copies(offer, profile, today=today)
    sources = tuple(source for source, _ in ranked)
    best_copy = as_copy(offer, sources[0])
    best_offer = replace(offer, description=best_copy.description, sources=sources)
    return to_saved_offer(best_offer, today=today)
