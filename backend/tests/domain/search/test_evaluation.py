"""Evaluation of one offer: the title first, then the rules in order (RF-01 to RF-03)."""

from datetime import timedelta

import pytest
from search_builders import (
    EUROPE,
    TODAY,
    make_filters,
    make_found,
    make_profile,
    make_saved,
)

from job_helper.domain.search.evaluation import evaluate_offer
from job_helper.domain.search.verdict import NOTICE_CODES, RULE_CODES


def test_title_is_checked_first() -> None:
    # Scenario 1: the title fails and the company is also excluded.
    offer = make_found(title="Frontend Developer", company="Example Labs")
    profile = make_profile(filters=make_filters(excluded_companies=("Example Labs",)))

    verdict = evaluate_offer(offer, profile, today=TODAY)

    assert verdict.excluded_rule == "title_not_matched"


@pytest.mark.parametrize(
    ("offer", "filters", "rule"),
    [
        (
            make_found(company="Example Labs", title="Junior Backend Developer"),
            make_filters(excluded_companies=("Example Labs",), excluded_title_words=("Junior",)),
            "excluded_company",
        ),
        (
            make_found(title="Junior Backend Developer", contract_type="Part-time"),
            make_filters(excluded_title_words=("Junior",), excluded_contract_types=("Part-time",)),
            "excluded_title_word",
        ),
        (
            make_found(seniority="Senior", workplace="on_site"),
            make_filters(excluded_seniority=("Senior",), workplace=("remote",)),
            "excluded_seniority",
        ),
        (
            make_found(workplace="on_site", posted_on=TODAY - timedelta(days=1)),
            make_filters(workplace=("remote",), max_offer_age_days=30),
            "workplace_not_wanted",
        ),
        (
            make_found(description="We use PHP.", posted_on=TODAY - timedelta(days=100)),
            make_filters(max_offer_age_days=30, excluded_technologies=("PHP",)),
            "offer_too_old",
        ),
    ],
)
def test_first_rule_wins(offer, filters, rule: str) -> None:
    # Scenario 2: two rules leave the offer out; only the first one in the table is kept.
    verdict = evaluate_offer(offer, make_profile(filters=filters), today=TODAY)

    assert verdict.excluded_rule == rule
    assert verdict.notices == ()


def test_location_rule_comes_after_the_filters() -> None:
    offer = make_found(description="German required.", countries=("US",), regions=())
    profile = make_profile(filters=make_filters(accepted_languages=("en",)), areas=EUROPE)

    verdict = evaluate_offer(offer, profile, today=TODAY)

    assert verdict.excluded_rule == "language_not_accepted"


def test_missing_data_keeps_the_offer_with_each_notice_once() -> None:
    # Scenario 10: every filter is set and the offer has none of the data they read.
    filters = make_filters(
        excluded_companies=("Example Labs",),
        excluded_contract_types=("Full-time",),
        excluded_seniority=("Senior",),
        workplace=("remote",),
        max_offer_age_days=30,
        excluded_technologies=("PHP",),
        excluded_description_words=("blockchain",),
        accepted_languages=("en",),
        excluded_sectors=("Gambling",),
    )
    offer = make_found(
        company=None,
        salary_min=None,
        salary_max=None,
        salary_currency=None,
        salary_period=None,
        posted_on=None,
        description=None,
        seniority=None,
        contract_type=None,
        workplace=None,
    )

    verdict = evaluate_offer(offer, make_profile(filters=filters), today=TODAY)

    assert verdict.passed
    assert sorted(verdict.notices) == sorted(
        [
            "company_unknown",
            "contract_type_unknown",
            "seniority_unknown",
            "workplace_unknown",
            "posting_date_unknown",
            "description_missing",
            "salary_not_stated",
        ]
    )
    assert len(verdict.notices) == len(set(verdict.notices))


def test_salary_not_stated_only_without_any_amount() -> None:
    no_amount = evaluate_offer(
        make_found(salary_min=None, salary_max=None), make_profile(), today=TODAY
    )
    one_amount = evaluate_offer(make_found(salary_min=None), make_profile(), today=TODAY)

    assert "salary_not_stated" in no_amount.notices
    assert "salary_not_stated" not in one_amount.notices


def test_saved_offer_gives_the_same_result_as_the_found_one() -> None:
    # Scenario 18, for a few offers that pass, leave out and keep notices.
    profile = make_profile(
        filters=make_filters(excluded_companies=("Other Labs",), max_offer_age_days=30),
        areas=EUROPE,
    )
    offers = [
        make_found(countries=("DE",)),
        make_found(company=None, posted_on=None, salary_min=None, salary_max=None),
        make_found(title="Frontend Developer"),
        make_found(company="Other Labs"),
    ]

    for found in offers:
        saved = make_saved(found)
        assert evaluate_offer(saved, profile, today=TODAY) == evaluate_offer(
            found, profile, today=TODAY
        )


def test_results_hold_only_codes() -> None:
    profile = make_profile(
        filters=make_filters(excluded_companies=("Example Labs",), workplace=("remote",)),
        areas=EUROPE,
    )
    offers = [
        make_found(title="Frontend Developer"),
        make_found(company="Example Labs"),
        make_found(workplace="on_site", countries=("DE",)),
        make_found(company=None, salary_min=None, salary_max=None),
        make_found(countries=("DE",), description="Must be based in Germany."),
    ]

    for offer in offers:
        verdict = evaluate_offer(offer, profile, today=TODAY)
        if verdict.excluded_rule is not None:
            assert verdict.excluded_rule in RULE_CODES
        assert set(verdict.notices) <= set(NOTICE_CODES)
