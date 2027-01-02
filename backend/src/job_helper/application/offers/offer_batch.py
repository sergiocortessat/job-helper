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
    # For a source that is asked country by country: the countries finished when this
    # batch was made, and how many there are. Both stay at 0 for the others.
    countries_done: int = 0
    countries_total: int = 0
    # The step that ends with this batch: all its answers are in this one or an earlier one.
    finished_step: str | None = None
