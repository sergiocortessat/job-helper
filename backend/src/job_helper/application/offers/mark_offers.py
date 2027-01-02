"""Use case: dismiss several offers at once, or undo it."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

from job_helper.application.ports import OfferStore

BulkStatus = Literal["dismissed", "new"]

# The status an offer has to have to be changed. Any other one is left as it is.
_CHANGES_FROM: dict[BulkStatus, BulkStatus] = {"dismissed": "new", "new": "dismissed"}


@dataclass(frozen=True)
class MarkedOffers:
    changed_ids: tuple[UUID, ...]


def mark_offers(
    offers: OfferStore,
    *,
    offer_ids: Sequence[UUID],
    status: BulkStatus,
    now: Callable[[], datetime],
) -> MarkedOffers:
    """Dismiss the `new` offers, or put the `dismissed` ones back to `new`.

    The other offers, and ids without an offer, are left as they are.
    """
    changed = offers.mark_many(offer_ids, status, from_status=_CHANGES_FROM[status], at=now())
    return MarkedOffers(tuple(changed))
