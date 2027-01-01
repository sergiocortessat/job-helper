"""What every source does with its search terms and with the entries it reads."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from job_helper.application.offers.offer_batch import OfferBatch
from job_helper.domain.offers.offer import FoundOffer
from job_helper.domain.profiles.search_profile import JobTitle
from job_helper.shared.text import normalize


@dataclass(frozen=True)
class ReadEntry:
    """An entry of an answer that could be read."""

    offer: FoundOffer
    unknown_places: tuple[str, ...]
    closes_at: datetime | None


def search_terms(job_titles: tuple[JobTitle, ...]) -> list[str]:
    """The titles and then the synonyms, without repeats that differ in accents or capitals."""
    titles = [job.title for job in job_titles]
    synonyms = [synonym for job in job_titles for synonym in job.synonyms]
    terms: dict[str, str] = {}
    for term in titles + synonyms:
        terms.setdefault(normalize(term), term)
    return list(terms.values())


class Batches:
    """Makes the batches of one `fetch`: no offer and no unknown place is given twice."""

    def __init__(self) -> None:
        self._given_ids: set[str] = set()
        self._given_places: set[str] = set()

    def build(
        self, entries: Sequence[ReadEntry | None], *, now: datetime, more_left: bool = False
    ) -> OfferBatch:
        """The batch of one answer. `None` is an entry that could not be read.

        Closed offers are left out.
        """
        offers: list[FoundOffer] = []
        places: list[str] = []
        for entry in entries:
            if entry is None:
                continue
            places.extend(entry.unknown_places)
            is_closed = entry.closes_at is not None and entry.closes_at <= now
            offer_id = entry.offer.source.external_id
            if not is_closed and offer_id not in self._given_ids:
                self._given_ids.add(offer_id)
                offers.append(entry.offer)
        return OfferBatch(
            offers=tuple(offers),
            skipped=sum(entry is None for entry in entries),
            unknown_places=self._new_places(places),
            more_left=more_left,
        )

    def unknown_place(self, place: str) -> OfferBatch:
        """A batch that only reports a place the source does not know."""
        return OfferBatch(offers=(), unknown_places=self._new_places([place]))

    def _new_places(self, places: Iterable[str]) -> tuple[str, ...]:
        new = tuple(place for place in dict.fromkeys(places) if place not in self._given_places)
        self._given_places.update(new)
        return new
