"""Use case: set the status of a saved offer."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from job_helper.application.offers.offer_content import (
    OfferStatus,
    SavedOffer,
    to_saved_offer,
)
from job_helper.application.offers.status_change import change_status
from job_helper.application.ports import OfferStore
from job_helper.shared.errors import OfferNotFoundError, SearchProfileNotFoundError


def mark_offer(
    offers: OfferStore,
    *,
    offer_id: UUID,
    status: OfferStatus,
    profile_id: UUID | None = None,
    now: Callable[[], datetime],
) -> SavedOffer:
    """Set the status and return the offer.

    With a profile, an offer asked back to `new` gets `saved` if that profile does not list
    it as new.

    Raise `OfferNotFoundError` or `SearchProfileNotFoundError` if one of them is not there.
    """
    at = now()
    if profile_id is not None:
        _mark_for_profile(offers, offer_id, status, profile_id=profile_id, at=at)
    elif not offers.mark(offer_id, status, at=at):
        raise OfferNotFoundError()
    offer = offers.load(offer_id)
    if offer is None:
        raise OfferNotFoundError()
    return to_saved_offer(offer, today=at.date())


def _mark_for_profile(
    offers: OfferStore,
    offer_id: UUID,
    status: OfferStatus,
    *,
    profile_id: UUID,
    at: datetime,
) -> None:
    with offers.open_batch() as writer:
        if not writer.lock_profile(profile_id):
            raise SearchProfileNotFoundError()
        found = writer.lock_offers([offer_id])
        if not found:
            raise OfferNotFoundError()
        change_status(writer, found[0], status, profile_id=profile_id, at=at)
