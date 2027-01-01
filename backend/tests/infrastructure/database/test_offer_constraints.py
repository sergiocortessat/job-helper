"""Postgres rejects the bad data of RNF-01, and the error names the rule, never the value."""

import math
from dataclasses import replace
from uuid import uuid4

import pytest
from offer_data import add_profile, make_evaluation, make_offer, make_source
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from job_helper.domain.offers.offer import Evaluation
from job_helper.infrastructure.database.offers import PostgresOfferStore
from job_helper.shared.errors import DatabaseRejectedDataError

SECRET = "private-marker-5519"

OFFER_RULES = [
    ("ck_offers_title_not_blank", {"title": "   "}),
    ("ck_offers_company_not_blank", {"company": ""}),
    ("ck_offers_description_not_blank", {"description": " "}),
    ("ck_offers_seniority_not_blank", {"seniority": ""}),
    ("ck_offers_contract_type_not_blank", {"contract_type": "\t"}),
    ("ck_offers_salary_min_is_amount", {"salary_min": -1.0}),
    ("ck_offers_salary_min_is_amount", {"salary_min": math.nan}),
    ("ck_offers_salary_max_is_amount", {"salary_max": -1.0}),
    ("ck_offers_salary_min_not_over_max", {"salary_min": 60000.0, "salary_max": 40000.0}),
    ("ck_offers_salary_currency_is_code", {"salary_currency": "eur"}),
    ("ck_offers_salary_currency_is_code", {"salary_currency": "EURO"}),
    ("ck_offers_salary_period_is_known", {"salary_period": "yearly"}),
    ("ck_offers_status_is_known", {"status": "archived"}),
    ("ck_offers_workplace_is_known", {"workplace": "office"}),
    ("ck_offers_regions_are_known", {"regions": ("mars",)}),
    ("ck_offers_countries_are_codes", {"countries": ("es",)}),
    ("ck_offers_countries_are_codes", {"countries": ("ESP",)}),
    ("ck_offers_worldwide_has_no_places", {"worldwide": True, "regions": ("europe",)}),
    ("ck_offers_worldwide_has_no_places", {"worldwide": True, "countries": ("ES",)}),
]

SOURCE_RULES = [
    ("ck_offer_sources_source_not_blank", {"source": " "}),
    ("ck_offer_sources_external_id_not_blank", {"external_id": ""}),
    ("ck_offer_sources_page_url_is_web_link", {"page_url": "ftp://jobs.example.test/1"}),
    ("ck_offer_sources_page_url_is_web_link", {"page_url": "jobs.example.test/1"}),
    ("ck_offer_sources_apply_url_is_web_link", {"apply_url": "mailto:hr@example.test"}),
]


@pytest.fixture
def store(empty_database):
    return PostgresOfferStore(empty_database)


@pytest.mark.parametrize(("constraint", "changes"), OFFER_RULES)
def test_postgres_rejects_a_bad_offer(store, constraint, changes):
    offer = make_offer(**changes)

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add(offer)

    assert caught.value.constraint == constraint
    assert store.load(offer.id) is None


@pytest.mark.parametrize(("constraint", "changes"), SOURCE_RULES)
def test_postgres_rejects_a_bad_source(store, constraint, changes):
    source = replace(make_source("job-1"), **changes)

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add(make_offer(sources=(source,)))

    assert caught.value.constraint == constraint


@pytest.mark.parametrize("field", ["title", "status", "status_changed_at", "added_at"])
def test_a_missing_required_value_is_rejected(store, field):
    offer = make_offer()
    offer = replace(offer, **{field: None})

    with pytest.raises(DatabaseRejectedDataError):
        store.add(offer)


def test_a_rejected_write_does_not_repeat_the_row(store):
    offer = make_offer(title=f"{SECRET} ", description=None, status="archived")

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add(offer)

    assert SECRET not in str(caught.value)
    assert SECRET not in repr(caught.value.constraint)


def test_the_same_source_and_id_twice_in_one_offer_is_rejected(store):
    offer = make_offer(sources=(make_source("job-1"), make_source("job-1")))

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add(offer)

    assert caught.value.constraint == "pk_offer_sources"


def test_a_source_of_a_missing_offer_is_rejected(empty_database):
    with pytest.raises(IntegrityError) as caught:
        with empty_database.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO offer_sources (source, external_id, offer_id, page_url, "
                    "apply_url) VALUES ('board', 'job-9', :offer, 'https://x.example.test', NULL)"
                ),
                {"offer": uuid4()},
            )

    assert "fk_offer_sources_offer_id_offers" in str(caught.value.orig)


def test_an_evaluation_that_did_not_pass_needs_a_rule(store, empty_database):
    offer = make_offer()
    store.add(offer)
    profile = add_profile(empty_database)

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add_evaluation(make_evaluation(offer.id, profile.id, passed=False))

    assert caught.value.constraint == "ck_evaluations_rule_only_when_not_passed"


def test_an_evaluation_that_passed_has_no_rule(store, empty_database):
    offer = make_offer()
    store.add(offer)
    profile = add_profile(empty_database)

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add_evaluation(
            make_evaluation(offer.id, profile.id, passed=True, excluded_rule="excluded_word")
        )

    assert caught.value.constraint == "ck_evaluations_rule_only_when_not_passed"


@pytest.mark.parametrize(
    ("changes", "constraint"),
    [
        ({"passed": False, "excluded_rule": " "}, "ck_evaluations_excluded_rule_not_blank"),
        ({"notices": ("",)}, "ck_evaluations_notices_not_empty"),
        ({"notices": ("Remote", "")}, "ck_evaluations_notices_not_empty"),
        ({"notices": (None,)}, "ck_evaluations_notices_not_empty"),
    ],
    ids=["blank rule", "empty notice", "empty notice among others", "null notice"],
)
def test_postgres_rejects_a_bad_evaluation(store, empty_database, changes, constraint):
    offer = make_offer()
    store.add(offer)
    profile = add_profile(empty_database)
    evaluation = make_evaluation(offer.id, profile.id, **changes)

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add_evaluation(evaluation)

    assert caught.value.constraint == constraint


def test_a_second_evaluation_for_the_same_offer_and_profile_is_rejected(store, empty_database):
    offer = make_offer()
    store.add(offer)
    profile = add_profile(empty_database)
    store.add_evaluation(make_evaluation(offer.id, profile.id))

    with pytest.raises(DatabaseRejectedDataError) as caught:
        store.add_evaluation(make_evaluation(offer.id, profile.id, notices=("Again",)))

    assert caught.value.constraint == "pk_evaluations"


def test_an_evaluation_of_a_missing_offer_or_profile_is_rejected(store, empty_database):
    profile = add_profile(empty_database)
    offer = make_offer()
    store.add(offer)

    with pytest.raises(DatabaseRejectedDataError) as missing_offer:
        store.add_evaluation(make_evaluation(uuid4(), profile.id))
    with pytest.raises(DatabaseRejectedDataError) as missing_profile:
        store.add_evaluation(make_evaluation(offer.id, uuid4()))

    assert missing_offer.value.constraint == "fk_evaluations_offer_id_offers"
    assert missing_profile.value.constraint == "fk_evaluations_profile_id_search_profiles"


def test_a_valid_offer_and_evaluation_are_accepted(store, empty_database):
    offer = make_offer(
        salary_min=40000.0,
        salary_currency="EUR",
        countries=("ES", "PT"),
        regions=(),
        worldwide=False,
        sources=(make_source("job-1", apply_url="http://apply.example.test/1"),),
    )
    store.add(offer)
    profile = add_profile(empty_database)
    store.add_evaluation(
        Evaluation(offer.id, profile.id, passed=False, excluded_rule="excluded_word", notices=())
    )

    assert store.load(offer.id).countries == ("ES", "PT")
