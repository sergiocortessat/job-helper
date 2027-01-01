"""The search profile table with the real database: its store and its constraints."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from job_helper.domain.profiles.search_profile import (
    Filters,
    JobTitle,
    SearchAreas,
    SearchProfile,
)
from job_helper.infrastructure.database.connection import create_database_engine
from job_helper.infrastructure.database.search_profiles import PostgresSearchProfileStore
from job_helper.shared.errors import (
    DatabaseUnavailableError,
    InvalidSearchProfileError,
    SearchProfileNameTakenError,
)

NOW = datetime(2026, 12, 30, 9, tzinfo=UTC)
RESUME_ID = uuid4()
EMPTY_FILTERS = Filters(
    excluded_title_words=(),
    excluded_description_words=(),
    excluded_technologies=(),
    excluded_seniority=(),
    excluded_companies=(),
    excluded_sectors=(),
    excluded_contract_types=(),
    accepted_languages=(),
    workplace=(),
    max_offer_age_days=None,
)


def profile(name: str = "Backend", **changes) -> SearchProfile:
    base = SearchProfile(
        id=uuid4(),
        name=name,
        version=1,
        created_at=NOW,
        updated_at=NOW,
        resume_id=RESUME_ID,
        work_country="ES",
        job_titles=(JobTitle("Backend developer", ("Backend engineer",)),),
        filters=replace(EMPTY_FILTERS, accepted_languages=("en",), max_offer_age_days=30),
        search_areas=SearchAreas(worldwide=False, regions=("europe",), countries=("PL",)),
        looking_for="Remote Python jobs\nNo consulting",
    )
    return replace(base, **changes)


@pytest.fixture
def store(empty_database):
    with empty_database.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO resumes (id, name, content, version, created_at, updated_at) "
                f"VALUES ('{RESUME_ID}', 'CV', '{{}}', 1, now(), now())"
            )
        )
    return PostgresSearchProfileStore(empty_database)


def test_a_saved_profile_reads_back_the_same(store):
    saved = profile()
    store.add(saved)

    assert store.load(saved.id) == saved


def test_an_unknown_profile_is_none(store):
    assert store.load(uuid4()) is None


def test_lists_by_name_whatever_the_capitals(store):
    for name in ("beta", "Alpha", "Gamma"):
        store.add(profile(name))

    assert [item.name for item in store.list()] == ["Alpha", "beta", "Gamma"]


def test_replaces_only_the_expected_version(store):
    saved = profile()
    store.add(saved)
    revised = replace(saved, name="Senior", version=2, looking_for="Remote only")

    assert store.replace(revised, expected_version=1) is True
    assert store.replace(replace(revised, name="Late"), expected_version=1) is False
    assert store.load(saved.id) == revised


def test_a_repeated_name_is_translated_to_its_error(store):
    store.add(profile("Backend"))

    with pytest.raises(SearchProfileNameTakenError) as caught:
        store.add(profile("BACKEND"))

    assert caught.value.code == "SEARCH_PROFILE_NAME_TAKEN"


def test_a_renamed_profile_may_not_take_another_name_and_may_change_its_capitals(store):
    store.add(profile("Backend"))
    other = profile("Other")
    store.add(other)

    with pytest.raises(SearchProfileNameTakenError):
        store.replace(replace(other, name="backend", version=2), expected_version=1)
    assert store.replace(replace(other, name="OTHER", version=2), expected_version=1) is True


def test_a_missing_cv_is_translated_to_a_field_error(store):
    with pytest.raises(InvalidSearchProfileError) as caught:
        store.add(replace(profile(), resume_id=uuid4()))

    assert caught.value.code == "INVALID_SEARCH_PROFILE"
    assert [(d.field, d.message) for d in caught.value.details] == [
        ("resume_id", "there is no saved CV with this id")
    ]


def test_several_profiles_can_use_the_same_cv(store):
    store.add(profile("Backend"))
    store.add(profile("Data"))

    assert len(store.list()) == 2


def test_reports_a_database_that_does_not_answer():
    engine = create_database_engine("postgresql://127.0.0.1:1/job_helper_test")

    with pytest.raises(DatabaseUnavailableError):
        PostgresSearchProfileStore(engine).list()


_VALID = {
    "name": "'Backend'",
    "work_country": "'ES'",
    "job_titles": """'[{"title": "Dev", "synonyms": []}]'""",
    "filters": "'{}'",
    "search_areas": """'{"worldwide": false, "regions": ["europe"], "countries": []}'""",
    "looking_for": "'Remote'",
    "version": "1",
    "resume_id": f"'{RESUME_ID}'",
}


@pytest.mark.parametrize(
    ("column", "value", "constraint"),
    [
        ("name", "' '", "ck_search_profiles_name_not_blank"),
        ("name", "E'\\n\\t'", "ck_search_profiles_name_not_blank"),
        ("work_country", "'es'", "ck_search_profiles_work_country_is_code"),
        ("work_country", "'ESP'", "ck_search_profiles_work_country_is_code"),
        ("work_country", "'E1'", "ck_search_profiles_work_country_is_code"),
        ("job_titles", "'{}'", "ck_search_profiles_job_titles_is_array"),
        ("job_titles", "'[]'", "ck_search_profiles_job_titles_not_empty"),
        ("filters", "'[]'", "ck_search_profiles_filters_is_object"),
        ("search_areas", "'[]'", "ck_search_profiles_search_areas_is_object"),
        ("version", "0", "ck_search_profiles_version_positive"),
        ("resume_id", f"'{uuid4()}'", "fk_search_profiles_resume_id_resumes"),
        ("name", "NULL", None),
        ("job_titles", "NULL", None),
        ("looking_for", "NULL", None),
    ],
)
def test_postgres_rejects_bad_data(empty_database, store, column, value, constraint):
    values = {**_VALID, column: value}
    statement = (
        "INSERT INTO search_profiles (id, name, resume_id, work_country, job_titles, filters, "
        "search_areas, looking_for, version, created_at, updated_at) VALUES "
        f"(gen_random_uuid(), {values['name']}, {values['resume_id']}, "
        f"{values['work_country']}, {values['job_titles']}, {values['filters']}, "
        f"{values['search_areas']}, {values['looking_for']}, {values['version']}, now(), now())"
    )

    with pytest.raises(IntegrityError) as caught, empty_database.begin() as connection:
        connection.execute(text(statement))

    assert caught.value.orig.diag.constraint_name == constraint


def test_postgres_rejects_a_repeated_name_whatever_the_capitals(empty_database, store):
    statement = (
        "INSERT INTO search_profiles (id, name, resume_id, work_country, job_titles, filters, "
        "search_areas, looking_for, version, created_at, updated_at) VALUES "
        f"(gen_random_uuid(), 'Backend', '{RESUME_ID}', 'ES', "
        """'[{"title": "Dev", "synonyms": []}]', '{}', """
        """'{"worldwide": true, "regions": [], "countries": []}', '', 1, now(), now()), """
        f"(gen_random_uuid(), 'BACKEND', '{RESUME_ID}', 'ES', "
        """'[{"title": "Dev", "synonyms": []}]', '{}', """
        """'{"worldwide": true, "regions": [], "countries": []}', '', 1, now(), now())"""
    )

    with pytest.raises(IntegrityError) as caught, empty_database.begin() as connection:
        connection.execute(text(statement))

    assert caught.value.orig.diag.constraint_name == "uq_search_profiles_name"


def test_a_profile_without_a_work_country_is_stored_as_null(store, empty_database):
    saved = profile(work_country=None)
    store.add(saved)

    assert store.load(saved.id) == saved
    with empty_database.connect() as connection:
        stored = connection.execute(
            text("SELECT work_country FROM search_profiles WHERE id = :id"), {"id": saved.id}
        ).scalar_one()
    assert stored is None
