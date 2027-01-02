"""Use case: set the status of a saved offer."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from job_helper.application.offers.offer_content import (
    OfferStatus,
    SavedOffer,
    to_saved_offer,
)
from job_helper.application.ports import OfferStore
from job_helper.shared.errors import OfferNotFoundError


def mark_offer(
    offers: OfferStore,
    *,
    offer_id: UUID,
    status: OfferStatus,
    now: Callable[[], datetime],
) -> SavedOffer:
    """Set the status and return the offer, or raise `OfferNotFoundError`."""
    if not offers.mark(offer_id, status, at=now()):
        raise OfferNotFoundError()
    offer = offers.load(offer_id)
    if offer is None:
        raise OfferNotFoundError()
    return to_saved_offer(offer)
