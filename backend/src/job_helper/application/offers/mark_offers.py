"""Use case: dismiss several offers at once, or undo it."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from job_helper.application.offers.status_change import change_status
from job_helper.application.ports import OfferStore
from job_helper.shared.errors import SearchProfileNotFoundError

BulkStatus = Literal["dismissed", "new"]

# The status an offer has to have to be changed. Any other one is left as it is.
_CHANGES_FROM: dict[BulkStatus, BulkStatus] = {"dismissed": "new", "new": "dismissed"}


@dataclass(frozen=True)
class MarkedOffers:
    changed_ids: tuple[UUID, ...]
    # The ones of `changed_ids` that were asked back to `new` and went to `saved`.
    saved_ids: tuple[UUID, ...] = ()


def mark_offers(
    offers: OfferStore,
    *,
    offer_ids: Sequence[UUID],
    status: BulkStatus,
    profile_id: UUID | None = None,
    now: Callable[[], datetime],
) -> MarkedOffers:
    """Dismiss the `new` offers, or put the `dismissed` ones back to `new`.

    The other offers, and ids without an offer, are left as they are. With a profile, an
    offer put back gets `saved` if that profile does not list it as new.

    Raise `SearchProfileNotFoundError` if there is no such profile.
    """
    from_status = _CHANGES_FROM[status]
    if profile_id is None:
        changed = offers.mark_many(offer_ids, status, from_status=from_status, at=now())
        return MarkedOffers(tuple(changed))

    at = now()
    changed, saved = [], []
    with offers.open_batch() as writer:
        if not writer.lock_profile(profile_id):
            raise SearchProfileNotFoundError()
        for offer in writer.lock_offers(offer_ids):
            if offer.status != from_status:
                continue
            given = change_status(writer, offer, status, profile_id=profile_id, at=at)
            changed.append(offer.id)
            if given == "saved":
                saved.append(offer.id)
    return MarkedOffers(tuple(changed), tuple(saved))
