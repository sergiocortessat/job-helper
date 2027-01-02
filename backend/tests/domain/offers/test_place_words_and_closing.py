"""The place of a title without the words that are not a place, the city flag and closing dates."""

from datetime import date

import pytest

from job_helper.domain.offers.offer import is_closed
from job_helper.domain.offers.title_place import has_city, split_place


@pytest.mark.parametrize(
    ("title", "rest", "place"),
    [
        ("Engineer (Remote, Hourly, Ireland)", "Engineer", "Ireland"),
        ("Engineer - Remote, Hourly, Ireland", "Engineer", "Ireland"),
        ("Engineer - Full-time, Contract, Poland", "Engineer", "Poland"),
        ("Engineer - Hybrid, Warsaw, Poland", "Engineer", "Warsaw, Poland"),
        ("Engineer - Warsaw, Poland", "Engineer", "Warsaw, Poland"),
    ],
)
def test_the_words_that_are_not_a_place_leave_the_place_and_keep_the_title(title, rest, place):
    assert split_place(title) == (rest, place)


def test_a_title_whose_only_place_words_are_not_places_is_not_split():
    assert split_place("Engineer - Remote") is None


@pytest.mark.parametrize(
    ("place", "expected"),
    [("Ireland", False), ("Poland", False), ("Warsaw, Poland", True)],
)
def test_a_place_has_a_city_only_when_it_has_a_part_before_its_country(place, expected):
    assert has_city(place) is expected


TODAY = date(2027, 1, 2)


@pytest.mark.parametrize(
    ("closes_on", "closed"),
    [(None, False), (date(2027, 1, 2), False), (date(2027, 1, 3), False), (date(2027, 1, 1), True)],
    ids=["no-date", "closes-today", "closes-tomorrow", "closed-yesterday"],
)
def test_an_offer_is_closed_only_after_its_closing_day(closes_on, closed):
    assert is_closed(closes_on, today=TODAY) is closed
