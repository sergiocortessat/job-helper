"""The offer use cases with fake stores: counts, the not-found answers and the marks."""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from offer_data import LATER, NOW, make_offer

from job_helper.application.offers.list_profile_offers import list_profile_offers
from job_helper.application.offers.load_offer import load_offer
from job_helper.application.offers.mark_offer import mark_offer
from job_helper.application.offers.offer_content import OfferSummary
from job_helper.domain.offers.offer import OFFER_STATUSES
from job_helper.domain.profiles.search_profile import SearchAreas
from job_helper.shared.errors import OfferNotFoundError, SearchProfileNotFoundError

PROFILE = uuid4()
MARK_TIME = datetime(2027, 1, 3, 9, tzinfo=UTC)


def summary(status: str, **changes) -> OfferSummary:
    base = OfferSummary(
        id=uuid4(),
        title="Backend engineer",
        company=None,
        worldwide=False,
        regions=("europe",),
        countries=(),
        workplace="remote",
        status=status,
        posted_on=None,
        added_at=NOW,
        status_changed_at=NOW,
        notices=(),
        closed=False,
        open_countries=(),
    )
    return OfferSummary(**{**base.__dict__, **changes})


@dataclass
class FakeProfiles:
    known: set[UUID] = field(default_factory=set)

    def load(self, profile_id):
        if profile_id not in self.known:
            return None
        areas = SearchAreas(worldwide=True, regions=(), countries=())
        return SimpleNamespace(work_country=None, search_areas=areas)


@dataclass
class FakeOffers:
    listed: list[OfferSummary] = field(default_factory=list)
    offers: dict = field(default_factory=dict)
    marks: list = field(default_factory=list)

    def list_for_profile(self, profile_id, *, today):
        return list(self.listed)

    def load(self, offer_id):
        return self.offers.get(offer_id)

    def mark(self, offer_id, status, *, at):
        self.marks.append((offer_id, status, at))
        if offer_id not in self.offers:
            return False
        self.offers[offer_id] = _with_status(self.offers[offer_id], status, at)
        return True


def _with_status(offer, status, at):
    changed = status != offer.status
    return replace(
        offer,
        status=status,
        status_changed_at=at if changed else offer.status_changed_at,
    )


def test_a_profile_without_offers_lists_nothing_and_counts_zero():
    profiles = FakeProfiles({PROFILE})

    listed = list_profile_offers(profiles, FakeOffers(), profile_id=PROFILE, now=lambda: NOW)

    assert listed.offers == ()
    assert listed.counts.__dict__ == dict.fromkeys(OFFER_STATUSES, 0)


def test_the_counts_match_the_listed_offers_in_every_status():
    listed = [summary(status) for status in OFFER_STATUSES] + [summary("new")]
    result = list_profile_offers(
        FakeProfiles({PROFILE}), FakeOffers(listed=listed), profile_id=PROFILE, now=lambda: NOW
    )

    assert len(result.offers) == len(listed)
    assert sum(result.counts.__dict__.values()) == len(result.offers)
    assert result.counts.new == 2
    assert result.counts.dismissed == 1


def test_an_unknown_profile_is_not_found():
    with pytest.raises(SearchProfileNotFoundError) as caught:
        list_profile_offers(FakeProfiles(), FakeOffers(), profile_id=PROFILE, now=lambda: NOW)

    assert caught.value.code == "SEARCH_PROFILE_NOT_FOUND"


def test_loading_a_missing_offer_is_not_found():
    with pytest.raises(OfferNotFoundError) as caught:
        load_offer(FakeOffers(), FakeProfiles(), uuid4(), now=lambda: NOW)

    assert caught.value.code == "OFFER_NOT_FOUND"


def test_loading_an_offer_keeps_its_description_and_sources():
    offer = make_offer(description="Full text.", company="Example Labs")
    offers = FakeOffers(offers={offer.id: offer})
    saved = load_offer(offers, FakeProfiles(), offer.id, now=lambda: NOW)

    assert saved.description == "Full text."
    assert [item.external_id for item in saved.sources] == [offer.sources[0].external_id]


def test_marking_returns_the_offer_with_the_new_status_and_its_date():
    offer = make_offer(status_changed_at=NOW)
    offers = FakeOffers(offers={offer.id: offer})

    saved = mark_offer(offers, offer_id=offer.id, status="applied", now=lambda: MARK_TIME)

    assert (saved.status, saved.status_changed_at) == ("applied", MARK_TIME)
    assert offers.marks == [(offer.id, "applied", MARK_TIME)]


def test_marking_the_same_status_keeps_the_date():
    offer = make_offer(status="applied", status_changed_at=LATER)
    offers = FakeOffers(offers={offer.id: offer})

    saved = mark_offer(offers, offer_id=offer.id, status="applied", now=lambda: MARK_TIME)

    assert saved.status_changed_at == LATER


def test_marking_a_missing_offer_is_not_found():
    with pytest.raises(OfferNotFoundError) as caught:
        mark_offer(FakeOffers(), offer_id=uuid4(), status="applied", now=lambda: MARK_TIME)

    assert caught.value.code == "OFFER_NOT_FOUND"
