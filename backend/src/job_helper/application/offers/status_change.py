"""What the use cases that mark offers share: the change of status seen by one profile."""

from dataclasses import replace
from datetime import date, datetime
from uuid import UUID

from job_helper.application.offers.offer_content import OfferStatus
from job_helper.application.ports import OfferBatchWriter
from job_helper.domain.offers.offer import Offer
from job_helper.domain.search.tally import is_listed


def change_status(
    writer: OfferBatchWriter,
    offer: Offer,
    status: OfferStatus,
    *,
    profile_id: UUID,
    at: datetime,
) -> OfferStatus:
    """Set the status the offer gets when `status` is asked for, and return it.

    An offer can go back to `new` only if the list of the profile would show it as new.
    If not, it goes to `saved`, so that it does not disappear from the list.
    """
    if status == "new" and offer.status != "new":
        status = _new_or_saved(writer, offer, profile_id, today=at.date())
    if status != offer.status:
        writer.set_status(offer.id, status, at=at)
    return status


def _new_or_saved(
    writer: OfferBatchWriter, offer: Offer, profile_id: UUID, *, today: date
) -> OfferStatus:
    passed = writer.passed(offer.id, profile_id)
    listed = is_listed(replace(offer, status="new"), passed, today=today)
    return "new" if listed else "saved"
