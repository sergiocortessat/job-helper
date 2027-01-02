"""Use case: list the offers of a search profile."""

from collections import Counter
from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from job_helper.application.offers.offer_content import OfferCounts, ProfileOffers
from job_helper.application.ports import OfferStore, SearchProfileStore
from job_helper.shared.errors import SearchProfileNotFoundError


def list_profile_offers(
    profiles: SearchProfileStore,
    offers: OfferStore,
    *,
    profile_id: UUID,
    now: Callable[[], datetime],
) -> ProfileOffers:
    """Return the listed offers and how many are in each status.

    Raise `SearchProfileNotFoundError` if there is no such profile.
    """
    if profiles.load(profile_id) is None:
        raise SearchProfileNotFoundError()
    # `now` is in UTC, so a closing date is compared with the day in UTC.
    listed = offers.list_for_profile(profile_id, today=now().date())
    counts = OfferCounts(**Counter(offer.status for offer in listed))
    return ProfileOffers(counts=counts, offers=tuple(listed))
