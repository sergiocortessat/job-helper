"""Each offer counts once in a search, however many copies, answers or marks it has."""

from datetime import date
from uuid import uuid4

from offer_data import make_offer

from job_helper.domain.offers.offer import FoundOffer, OfferSource
from job_helper.domain.search.duplicates import JoinedOffer
from job_helper.domain.search.tally import Tally, is_listed

TODAY = date(2027, 1, 10)


def _found(
    title: str = "Backend engineer",
    company: str | None = "Acme",
    source: str = "jobicy",
    external_id: str = "job-1",
) -> JoinedOffer:
    offer_source = OfferSource(
        source=source, external_id=external_id, page_url=None, apply_url=None
    )
    found = FoundOffer(
        title=title,
        company=company,
        worldwide=False,
        regions=("europe",),
        countries=(),
        workplace="remote",
        description=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        seniority=None,
        contract_type=None,
        posted_on=None,
        closes_on=None,
        source=offer_source,
    )
    return JoinedOffer(offer=found, sources=(offer_source,))


def test_an_offer_recorded_twice_counts_once_and_keeps_its_first_listing() -> None:
    tally = Tally()
    offer_id = uuid4()
    tally.record_saved(offer_id, _found(), listed_before=False, listed_now=True, by_title=False)
    tally.record_saved(offer_id, _found(), listed_before=True, listed_now=True, by_title=False)
    counts = tally.counts()
    assert (counts.new, counts.already_listed, counts.read) == (1, 0, 1)


def test_an_offer_listed_before_is_already_listed() -> None:
    tally = Tally()
    tally.record_saved(uuid4(), _found(), listed_before=True, listed_now=True, by_title=False)
    assert tally.counts().already_listed == 1
    assert tally.counts().new == 0


def test_an_offer_that_leaves_the_list_is_excluded_by_rules() -> None:
    tally = Tally()
    tally.record_saved(uuid4(), _found(), listed_before=True, listed_now=False, by_title=False)
    counts = tally.counts()
    assert (counts.excluded_by_rules, counts.already_listed, counts.excluded_by_title) == (1, 0, 0)


def test_an_offer_left_out_by_title_is_counted_once_even_when_found_twice() -> None:
    tally = Tally()
    tally.record_not_saved(_found(source="jobicy", external_id="a"))
    tally.record_not_saved(_found(source="jobicy", external_id="a"))
    assert tally.counts().excluded_by_title == 1


def test_a_copy_found_later_in_another_source_is_not_counted_as_left_out_twice() -> None:
    tally = Tally()
    tally.record_not_saved(
        _found(title="Sales lead", company=None, source="jobicy", external_id="a")
    )
    tally.record_not_saved(
        _found(title="Sales lead", company=None, source="himalayas", external_id="b")
    )
    assert tally.counts().excluded_by_title == 2


def test_an_offer_first_left_out_and_later_saved_is_no_longer_left_out() -> None:
    tally = Tally()
    found = _found()
    tally.record_not_saved(found)
    tally.record_saved(uuid4(), found, listed_before=False, listed_now=True, by_title=False)
    counts = tally.counts()
    assert (counts.excluded_by_title, counts.new) == (0, 1)


def test_an_offer_saved_that_fails_the_title_rule_counts_as_left_out_by_title() -> None:
    tally = Tally()
    tally.record_saved(uuid4(), _found(), listed_before=False, listed_now=False, by_title=True)
    counts = tally.counts()
    assert (counts.excluded_by_title, counts.excluded_by_rules) == (1, 0)


def test_a_new_offer_is_listed_only_when_it_passes_and_is_not_closed() -> None:
    offer = make_offer()
    assert is_listed(offer, True, today=TODAY)
    assert not is_listed(offer, False, today=TODAY)
    assert not is_listed(offer, None, today=TODAY)


def test_a_closed_offer_is_left_out_the_day_after_it_closes_but_not_the_day_itself() -> None:
    closed_today = make_offer(closes_on=TODAY)
    closed_yesterday = make_offer(closes_on=date(2027, 1, 9))
    assert is_listed(closed_today, True, today=TODAY)
    assert not is_listed(closed_yesterday, True, today=TODAY)


def test_an_offer_without_a_closing_date_is_not_closed() -> None:
    assert is_listed(make_offer(closes_on=None), True, today=TODAY)


def test_a_marked_offer_stays_listed_whatever_the_rules_say() -> None:
    marked = make_offer(status="saved", closes_on=date(2026, 1, 1))
    assert is_listed(marked, False, today=TODAY)
