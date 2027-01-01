"""The filters of a profile: one at a time, two at once, missing data (RF-04 to RF-06)."""

from datetime import timedelta

import pytest
from search_builders import NO_FILTERS, TODAY, make_filters, make_found

from job_helper.domain.search.filters import check_filters
from job_helper.domain.search.verdict import Verdict


@pytest.mark.parametrize(
    ("offer", "filters", "rule"),
    [
        (
            make_found(company="Example Labs"),
            {"excluded_companies": ("Example Labs",)},
            "excluded_company",
        ),
        (
            make_found(title="Junior Backend Developer"),
            {"excluded_title_words": ("Junior",)},
            "excluded_title_word",
        ),
        (
            make_found(contract_type="Full-time"),
            {"excluded_contract_types": ("Full-time",)},
            "excluded_contract_type",
        ),
        (make_found(seniority="Senior"), {"excluded_seniority": ("Senior",)}, "excluded_seniority"),
        (make_found(workplace="on_site"), {"workplace": ("remote",)}, "workplace_not_wanted"),
        (
            make_found(posted_on=TODAY - timedelta(days=31)),
            {"max_offer_age_days": 30},
            "offer_too_old",
        ),
        (
            make_found(title="Backend Developer PHP"),
            {"excluded_technologies": ("PHP",)},
            "excluded_technology",
        ),
        (
            make_found(description="We use PHP every day."),
            {"excluded_technologies": ("PHP",)},
            "excluded_technology",
        ),
        (
            make_found(description="Blockchain platform."),
            {"excluded_description_words": ("blockchain",)},
            "excluded_description_word",
        ),
        (
            make_found(description="German required."),
            {"accepted_languages": ("en",)},
            "language_not_accepted",
        ),
    ],
)
def test_each_filter_alone_leaves_the_offer_out(offer, filters, rule: str) -> None:
    # Scenario 11: one filter at a time, with an offer that matches it.
    verdict = check_filters(offer, make_filters(**filters), today=TODAY)

    assert verdict == Verdict(excluded_rule=rule)


def test_empty_filters_do_nothing() -> None:
    assert (
        check_filters(make_found(salary_min=None, description=None), NO_FILTERS, today=TODAY)
        == Verdict()
    )


def test_the_sector_is_not_checked() -> None:
    offer = make_found(description="A gambling platform for sports betting.")

    verdict = check_filters(offer, make_filters(excluded_sectors=("Gambling",)), today=TODAY)

    assert verdict == Verdict()


@pytest.mark.parametrize(
    ("title", "word", "left_out"),
    [
        ("Backend Developer (JUNIOR)", "junior", True),
        ("Juniors Backend Developer", "junior", False),
        ("Senior Backend Developer", "Sénior", True),
        ("Backend Developer", "Sénior", False),
    ],
)
def test_words_are_whole_words_without_capitals_or_accents(
    title: str, word: str, left_out: bool
) -> None:
    verdict = check_filters(
        make_found(title=title), make_filters(excluded_title_words=(word,)), today=TODAY
    )

    assert (verdict.excluded_rule == "excluded_title_word") is left_out


@pytest.mark.parametrize(
    ("contract_type", "excluded", "left_out"),
    [
        ("Full-time, Part-time", ("Part-time",), False),
        ("Full-time, Part-time", ("Part-time", "Full-time"), True),
        ("Part-time", ("Part-time",), True),
    ],
)
def test_contract_types_leave_out_only_when_all_are_excluded(
    contract_type: str, excluded: tuple[str, ...], left_out: bool
) -> None:
    verdict = check_filters(
        make_found(contract_type=contract_type),
        make_filters(excluded_contract_types=excluded),
        today=TODAY,
    )

    assert (verdict.excluded_rule == "excluded_contract_type") is left_out


@pytest.mark.parametrize(
    ("seniority", "excluded", "left_out"),
    [
        ("Mid-level, Senior", ("Senior",), False),
        ("Mid-level, Senior", ("Senior", "Mid-level"), True),
        ("Senior", ("Senior",), True),
    ],
)
def test_levels_leave_out_only_when_all_are_excluded(
    seniority: str, excluded: tuple[str, ...], left_out: bool
) -> None:
    # Scenario 12: "Mid-level, Senior" stays while "Senior" is excluded.
    verdict = check_filters(
        make_found(seniority=seniority), make_filters(excluded_seniority=excluded), today=TODAY
    )

    assert (verdict.excluded_rule == "excluded_seniority") is left_out


@pytest.mark.parametrize(
    ("filters", "offer", "rule"),
    [
        (
            {"workplace": ("remote",), "max_offer_age_days": 30},
            make_found(workplace="on_site", posted_on=TODAY - timedelta(days=90)),
            "workplace_not_wanted",
        ),
        (
            {"excluded_contract_types": ("Full-time",), "excluded_seniority": ("Mid-level",)},
            make_found(),
            "excluded_contract_type",
        ),
        (
            {"excluded_companies": ("Example Labs",), "excluded_title_words": ("Backend",)},
            make_found(),
            "excluded_company",
        ),
        (
            {"excluded_technologies": ("PHP",), "excluded_description_words": ("blockchain",)},
            make_found(description="PHP and blockchain."),
            "excluded_technology",
        ),
        (
            {"max_offer_age_days": 30, "excluded_technologies": ("PHP",)},
            make_found(description="We use PHP.", posted_on=TODAY - timedelta(days=90)),
            "offer_too_old",
        ),
    ],
)
def test_two_filters_at_once_keep_the_order(filters, offer, rule: str) -> None:
    verdict = check_filters(offer, make_filters(**filters), today=TODAY)

    assert verdict == Verdict(excluded_rule=rule)


def test_the_offer_age_limit_on_the_exact_day() -> None:
    # CB-02: exactly as old as the maximum stays; a date after today stays too.
    same_day = make_found(posted_on=TODAY - timedelta(days=30))
    future = make_found(posted_on=TODAY + timedelta(days=3))
    too_old = make_found(posted_on=TODAY - timedelta(days=31))
    filters = make_filters(max_offer_age_days=30)

    assert check_filters(same_day, filters, today=TODAY) == Verdict()
    assert check_filters(future, filters, today=TODAY) == Verdict()
    assert check_filters(too_old, filters, today=TODAY).excluded_rule == "offer_too_old"


def test_missing_data_keeps_the_offer_with_a_notice() -> None:
    offer = make_found(seniority=None, contract_type=None, company=None, posted_on=None)
    filters = make_filters(
        excluded_seniority=("Senior",),
        excluded_contract_types=("Full-time",),
        excluded_companies=("Example Labs",),
        max_offer_age_days=30,
    )

    verdict = check_filters(offer, filters, today=TODAY)

    assert verdict.passed
    assert set(verdict.notices) == {
        "seniority_unknown",
        "contract_type_unknown",
        "company_unknown",
        "posting_date_unknown",
    }


@pytest.mark.parametrize(
    ("description", "left_out"),
    [
        ("German required.", True),
        ("German preferred.", False),
        ("English or German required.", False),
        ("you must polish the product.", False),
        ("Polish required.", True),
        ("Fluent in German.", True),
        ("German is a plus.", False),
        ("German and English required.", True),
        ("Speaking German at B2 level.", True),
    ],
)
def test_required_languages(description: str, left_out: bool) -> None:
    # Scenario 13 and RF-06: only English is accepted.
    verdict = check_filters(
        make_found(description=description),
        make_filters(accepted_languages=("en",)),
        today=TODAY,
    )

    assert (verdict.excluded_rule == "language_not_accepted") is left_out


def test_an_accepted_language_is_not_a_requirement_to_leave_out() -> None:
    verdict = check_filters(
        make_found(description="German required."),
        make_filters(accepted_languages=("de",)),
        today=TODAY,
    )

    assert verdict == Verdict()


def test_a_sentence_with_a_rejected_language_and_an_accepted_one_in_a_list() -> None:
    # Only the sentence that requires the rejected language leaves the offer out.
    verdict = check_filters(
        make_found(description="We have a German office. English required."),
        make_filters(accepted_languages=("en",)),
        today=TODAY,
    )

    assert verdict == Verdict()
