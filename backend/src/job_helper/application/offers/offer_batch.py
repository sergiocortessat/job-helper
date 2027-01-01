"""What a job source gives for each answer it reads."""

from dataclasses import dataclass

from job_helper.domain.offers.offer import FoundOffer


@dataclass(frozen=True)
class OfferBatch:
    """The offers of one answer, and what could not be read from it."""

    offers: tuple[FoundOffer, ...]
    # Entries of the answer without a title, an id or a page link.
    skipped: int = 0
    # Place names that match no country or region.
    unknown_places: tuple[str, ...] = ()
    # The source has offers that were not read.
    more_left: bool = False
