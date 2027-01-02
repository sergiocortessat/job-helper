"""How well the places of a copy fit a search profile (RF-05). Lower is better."""

import pytest
from search_builders import make_areas

from job_helper.domain.search.fit import fit_rank

HAND_PICKED = make_areas(worldwide=False, regions=(), countries=("ES", "DE"))
ONLY_REGIONS = make_areas(worldwide=False, regions=("europe",), countries=())


def test_hand_chosen_countries_in_stored_order() -> None:
    # Scenario 2: the profile chose ES, then DE, with no "You work from".
    spain = fit_rank(False, (), ("ES",), None, HAND_PICKED)
    germany = fit_rank(False, (), ("DE",), None, HAND_PICKED)
    both = fit_rank(False, (), ("DE", "ES"), None, HAND_PICKED)

    assert spain < germany
    assert both == spain


def test_a_region_that_holds_a_chosen_country_ranks_with_that_country() -> None:
    # Europe holds Spain, which is chosen: the copy ranks at the position of Spain.
    chosen = fit_rank(False, (), ("ES",), None, HAND_PICKED)
    region = fit_rank(False, ("europe",), (), None, HAND_PICKED)

    assert region == chosen


def test_any_chosen_region_comes_before_worldwide_and_nothing_fitting_ranks_last() -> None:
    region = fit_rank(False, ("europe",), (), None, ONLY_REGIONS)
    worldwide = fit_rank(True, (), (), None, ONLY_REGIONS)
    nothing = fit_rank(False, (), ("US",), None, ONLY_REGIONS)

    assert region < worldwide < nothing


def test_ties_give_the_same_rank() -> None:
    first = fit_rank(False, (), ("DE",), None, HAND_PICKED)
    second = fit_rank(False, (), ("DE",), None, HAND_PICKED)

    assert first == second


@pytest.mark.parametrize(
    ("worldwide", "regions", "countries", "expected"),
    [
        (False, (), ("PL",), 0),
        (True, (), (), 1),
        (False, (), ("FR",), 2),
    ],
)
def test_with_a_country_of_work(worldwide, regions, countries, expected) -> None:
    # The place that includes the country of work first, then worldwide, then the rest.
    assert fit_rank(worldwide, regions, countries, "PL", HAND_PICKED) == expected


def test_a_region_that_includes_the_country_of_work_fits() -> None:
    assert fit_rank(False, ("europe",), (), "PL", HAND_PICKED) == 0
