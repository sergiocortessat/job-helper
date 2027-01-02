"""The place in a job title (RF-16). Fictional titles; a place is a country name."""

import pytest

from job_helper.domain.offers.title_place import split_place


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Software Engineer - Warsaw, Poland", ("Software Engineer", "Warsaw, Poland")),
        ("Backend Developer, Germany", ("Backend Developer", "Germany")),
        ("Engineer (Madrid, Spain)", ("Engineer", "Madrid, Spain")),
        ("Data Engineer – Madrid, Spain", ("Data Engineer", "Madrid, Spain")),
        ("Data | Madrid, Spain", ("Data", "Madrid, Spain")),
    ],
)
def test_a_place_after_a_dash_brackets_pipe_or_comma_is_split(title, expected) -> None:
    assert split_place(title) == expected


@pytest.mark.parametrize(
    "title",
    [
        # Scenario 10: a team name is not a country, so the title stays whole.
        "Engineer - Payments, Poland team",
        # A language is not a place, and the title has no place at all.
        "C++ - Python",
        # A city alone is not a country.
        "Engineer - Warsaw",
        # A region is not a country.
        "Engineer - Nordics",
        # Nothing is left once the place is taken out.
        "Poland",
        "",
    ],
)
def test_titles_that_are_not_a_place_are_not_split(title) -> None:
    assert split_place(title) is None


def test_the_same_title_with_two_places_splits_each_place() -> None:
    assert split_place("Engineer - Warsaw, Poland") == ("Engineer", "Warsaw, Poland")
    assert split_place("Engineer - Berlin, Germany") == ("Engineer", "Berlin, Germany")
