"""Use case: read a saved offer."""

from uuid import UUID

from job_helper.application.offers.offer_content import SavedOffer, to_saved_offer
from job_helper.application.ports import OfferStore
from job_helper.shared.errors import OfferNotFoundError


def load_offer(offers: OfferStore, offer_id: UUID) -> SavedOffer:
    """Return the offer with its sources, or raise `OfferNotFoundError`."""
    offer = offers.load(offer_id)
    if offer is None:
        raise OfferNotFoundError()
    return to_saved_offer(offer)
