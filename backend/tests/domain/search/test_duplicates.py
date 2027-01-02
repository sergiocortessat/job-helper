"""Duplicates: same offers, and how their details join (RF-15 to RF-18, CB-01 to CB-04)."""

from datetime import timedelta

import pytest
from search_builders import NOW, TODAY, make_found, make_saved, make_source

from job_helper.domain.search.duplicates import (
    duplicate_key,
    is_same_offer,
    join_duplicates,
    join_saved_offer,
)


@pytest.mark.parametrize(
    "title",
    [
        "Backend Developer (m/f/d)",
        "Backend Developer (f/m/x)",
        "Backend Developer (m/w/d)",
        "Backend Developer (all genders)",
        "backend developer",
        "BACKEND DEVELOPER!",
    ],
)
def test_gender_endings_and_capitals_do_not_count(title: str) -> None:
    assert duplicate_key(title, "Example Labs") == ("backend developer", "example labs")


def test_a_gender_ending_with_a_slash_a_does_not_count() -> None:
    assert duplicate_key("Desarrollador/a Backend", "Example Labs") == duplicate_key(
        "Desarrollador Backend", "Example Labs"
    )


def test_c_c_plus_and_c_sharp_stay_apart() -> None:
    keys = {
        duplicate_key("C Developer", "Example Labs"),
        duplicate_key("C++ Developer", "Example Labs"),
        duplicate_key("C# Developer", "Example Labs"),
    }
    assert len(keys) == 3


@pytest.mark.parametrize(
    ("title", "company"),
    [("—", "Example Labs"), ("Backend Developer", "..."), ("Backend Developer", None)],
)
def test_punctuation_only_or_no_company_gives_no_key(title: str, company: str | None) -> None:
    # CB-01: a title or a company that is only punctuation gives no comparison key.
    assert duplicate_key(title, company) is None


def test_without_a_company_offers_are_never_joined_by_title() -> None:
    # Scenario 15: two offers without a company and the same title stay apart.
    offers = [make_found(company=None), make_found(company=None, source=make_source("b", "2"))]

    assert len(join_duplicates(offers)) == 2


def test_c_and_c_sharp_offers_from_one_company_stay_apart() -> None:
    # Scenario 15: "C++" and "C#" are different offers.
    offers = [
        make_found(title="C++ Developer"),
        make_found(title="C# Developer", source=make_source("b", "2")),
    ]

    assert len(join_duplicates(offers)) == 2


def test_the_same_offer_from_two_sources_is_joined() -> None:
    # Scenario 14: one copy has "(m/f/d)" and other places.
    first = make_found(title="Backend Developer (m/f/d)", countries=("PL",))
    second = make_found(
        title="Backend Developer", countries=("DE",), source=make_source("other", "9")
    )

    joined = join_duplicates([first, second])

    assert len(joined) == 1
    assert joined[0].offer.countries == ("DE", "PL")
    assert {source.source for source in joined[0].sources} == {"example-board", "other"}


def test_three_copies_are_joined_into_one_offer() -> None:
    # Three copies: two with places and one without.
    copies = [
        make_found(countries=("US",)),
        make_found(countries=(), source=make_source("b", "2")),
        make_found(
            title="Backend Developer (m/f/d)", countries=("PL",), source=make_source("c", "3")
        ),
    ]

    joined = join_duplicates(copies)

    assert len(joined) == 1
    assert joined[0].offer.countries == ("PL", "US")
    assert len(joined[0].sources) == 3


def test_a_copy_without_places_takes_the_places_of_the_other() -> None:
    # Scenario 16: one copy for the United States and one without places.
    with_places = make_found(countries=("US",))
    without = make_found(countries=(), source=make_source("other", "9"))

    joined = join_duplicates([with_places, without])

    assert joined[0].offer.countries == ("US",)
    assert joined[0].offer.worldwide is False


def test_worldwide_wins_over_any_places() -> None:
    worldwide = make_found(worldwide=True, countries=())
    germany = make_found(countries=("DE",), source=make_source("other", "9"))

    joined = join_duplicates([germany, worldwide])

    assert joined[0].offer.worldwide is True
    assert joined[0].offer.countries == ()


def test_the_places_of_the_copies_are_united() -> None:
    regions = make_found(regions=("europe",))
    asia = make_found(regions=("asia",), source=make_source("other", "9"))

    joined = join_duplicates([regions, asia])

    assert joined[0].offer.regions == ("asia", "europe")


def test_a_missing_detail_is_taken_from_the_other_copy() -> None:
    # RF-17: no description, company or workplace in the first copy. Both copies have the
    # same source and id, so they are joined even without a company.
    first = make_found(description=None, company=None, workplace=None)
    second = make_found(description="We build APIs.", company="Example Labs", workplace="hybrid")

    offer = join_duplicates([first, second])[0].offer

    assert offer.description == "We build APIs."
    assert offer.company == "Example Labs"
    assert offer.workplace == "hybrid"


def test_the_first_copy_wins_when_both_have_a_detail() -> None:
    first = make_found(description="First text.", seniority="Senior")
    second = make_found(
        description="Second text.", seniority="Junior", source=make_source("other", "9")
    )

    offer = join_duplicates([first, second])[0].offer

    assert offer.description == "First text."
    assert offer.seniority == "Senior"


def test_the_later_dates_win() -> None:
    first = make_found(posted_on=TODAY - timedelta(days=10), closes_on=TODAY + timedelta(days=5))
    second = make_found(
        posted_on=TODAY - timedelta(days=2),
        closes_on=TODAY + timedelta(days=20),
        source=make_source("other", "9"),
    )

    offer = join_duplicates([first, second])[0].offer

    assert offer.posted_on == TODAY - timedelta(days=2)
    assert offer.closes_on == TODAY + timedelta(days=20)


def test_a_date_missing_in_one_copy_means_no_date() -> None:
    # RF-03: the offer has no closing date if one copy has none.
    first = make_found(closes_on=None)
    second = make_found(closes_on=TODAY + timedelta(days=20), source=make_source("other", "9"))

    assert join_duplicates([first, second])[0].offer.closes_on is None


def test_the_salary_comes_whole_from_one_copy() -> None:
    # RF-17: the first copy has a minimum in euros and no maximum.
    first = make_found(salary_min=50000.0, salary_max=None, salary_currency="EUR")
    second = make_found(
        salary_min=40000.0,
        salary_max=45000.0,
        salary_currency="PLN",
        salary_period="monthly",
        source=make_source("other", "9"),
    )

    offer = join_duplicates([first, second])[0].offer

    assert (offer.salary_min, offer.salary_max, offer.salary_currency) == (50000.0, None, "EUR")
    assert offer.salary_period == "annual"


def test_the_salary_of_the_other_copy_when_only_it_has_one() -> None:
    first = make_found(salary_min=None, salary_max=None, salary_currency=None, salary_period=None)
    second = make_found(
        salary_min=40000.0,
        salary_max=45000.0,
        salary_currency="PLN",
        salary_period="monthly",
        source=make_source("other", "9"),
    )

    offer = join_duplicates([first, second])[0].offer

    assert (offer.salary_min, offer.salary_max, offer.salary_currency) == (40000.0, 45000.0, "PLN")
    assert offer.salary_period == "monthly"


def test_the_same_source_and_id_appear_once_even_when_titles_differ() -> None:
    # CB-04.
    first = make_found(title="Backend Developer")
    second = make_found(title="Frontend Developer")

    joined = join_duplicates([first, second])

    assert len(joined) == 1
    assert len(joined[0].sources) == 1


def test_groups_keep_the_order_of_their_first_appearance() -> None:
    first = make_found(title="Backend Developer")
    other = make_found(title="Data Engineer", company="Other Labs", source=make_source("b", "2"))
    copy = make_found(title="Backend Developer (m/f/d)", source=make_source("c", "3"))

    joined = join_duplicates([first, other, copy])

    assert [item.offer.title for item in joined] == ["Backend Developer", "Data Engineer"]


def test_an_empty_list_joins_into_an_empty_list() -> None:
    assert join_duplicates([]) == []


def test_a_saved_offer_found_again_keeps_its_id_status_and_dates() -> None:
    # Scenario 17: a saved offer marked "dismissed" is found again from another source.
    saved_found = make_found(countries=("PL",))
    saved = make_saved(saved_found, status="dismissed")
    found = join_duplicates([make_found(countries=("DE",), source=make_source("other", "9"))])[0]

    assert is_same_offer(saved, found)
    joined = join_saved_offer(saved, found)

    assert joined.id == saved.id
    assert joined.status == "dismissed"
    assert joined.added_at == NOW
    assert joined.status_changed_at == NOW
    assert joined.countries == ("DE", "PL")
    assert {source.source for source in joined.sources} == {"example-board", "other"}


def test_the_saved_copy_is_the_first_one_for_the_details() -> None:
    saved = make_saved(make_found(description="Saved text."), status="saved")
    found = join_duplicates([make_found(description="Found text.", source=make_source("o", "9"))])[
        0
    ]

    assert join_saved_offer(saved, found).description == "Saved text."


def test_a_saved_offer_keeps_its_places_when_the_found_copy_is_worldwide() -> None:
    saved = make_saved(make_found(countries=("PL",)))
    found = join_duplicates(
        [make_found(worldwide=True, countries=(), source=make_source("o", "9"))]
    )[0]

    joined = join_saved_offer(saved, found)

    assert joined.worldwide is True
    assert joined.countries == ()


def test_the_same_source_and_id_is_the_same_offer() -> None:
    saved = make_saved(make_found(title="Backend Developer", company=None))
    found = join_duplicates([make_found(title="Data Engineer", company=None)])[0]

    assert is_same_offer(saved, found) is True


def test_different_offers_are_not_the_same() -> None:
    saved = make_saved(make_found(title="Backend Developer"))
    found = join_duplicates([make_found(title="Data Engineer", source=make_source("other", "9"))])[
        0
    ]

    assert is_same_offer(saved, found) is False
