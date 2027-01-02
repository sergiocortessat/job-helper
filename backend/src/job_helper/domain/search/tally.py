"""Counts the offers of one search. It lives in memory while the search runs."""

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from job_helper.domain.offers.offer import Offer
from job_helper.domain.search.duplicates import JoinedOffer, comparison_key
from job_helper.domain.search.run import SearchCounts


def is_listed(offer: Offer, passed: bool | None, *, today: date) -> bool:
    """Say whether the offer list of a profile shows the offer.

    `passed` is what the evaluation of the profile says, or `None` without one. An offer
    that the person marked is always listed. A new one has to pass and not be closed.
    """
    if offer.status != "new":
        return True
    closed = offer.closes_on is not None and offer.closes_on < today
    return passed is True and not closed


@dataclass
class _Found:
    """One saved offer that this search found."""

    listed_before: bool
    listed_now: bool
    by_title: bool
    # Saved as `dismissed` because the person had dismissed the other ads of its job.
    dismissed_on_arrival: bool = False


class Tally:
    """Each offer counts once, however many copies or answers hold it."""

    def __init__(self) -> None:
        self._saved: dict[UUID, _Found] = {}
        # The offers that were left out by their title and not saved.
        self._not_saved: set[tuple[str, ...]] = set()

    def record_saved(
        self,
        offer_id: UUID,
        found: JoinedOffer,
        *,
        listed_before: bool,
        listed_now: bool,
        by_title: bool,
    ) -> None:
        """Count a saved offer. `listed_before` is kept from the first time it is recorded."""
        for source in found.sources:
            self._not_saved.discard(("id", source.source, source.external_id))
        key = comparison_key(found.offer.title, found.offer.company)
        if key is not None:
            self._not_saved.discard(("title", key))

        known = self._saved.setdefault(offer_id, _Found(listed_before, listed_now, by_title))
        known.listed_now = listed_now
        known.by_title = by_title

    def record_dismissed(self, offer_id: UUID, found: JoinedOffer) -> None:
        """Count a new offer that is saved as `dismissed`. It is never new in this search."""
        self.record_saved(offer_id, found, listed_before=False, listed_now=False, by_title=False)
        self._saved[offer_id].dismissed_on_arrival = True

    def record_not_saved(self, found: JoinedOffer) -> None:
        """Count an offer that is left out by its title and not saved."""
        key = comparison_key(found.offer.title, found.offer.company)
        if key is not None:
            self._not_saved.add(("title", key))
        else:
            source = found.offer.source
            self._not_saved.add(("id", source.source, source.external_id))

    def counts(self) -> SearchCounts:
        listed = [
            found
            for found in self._saved.values()
            if found.listed_now and not found.dismissed_on_arrival
        ]
        left_out = [
            found
            for found in self._saved.values()
            if not found.listed_now or found.dismissed_on_arrival
        ]
        by_title = sum(found.by_title and not found.dismissed_on_arrival for found in left_out)
        return SearchCounts(
            new=sum(not found.listed_before for found in listed),
            already_listed=sum(found.listed_before for found in listed),
            excluded_by_title=by_title + len(self._not_saved),
            excluded_by_rules=len(left_out) - by_title,
        )
