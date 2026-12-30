from dataclasses import replace
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from job_helper.domain.documents.master import (
    MasterBullet,
    MasterCv,
    MasterProject,
    MasterRole,
    MasterSection,
)
from job_helper.domain.resumes.resume import Resume
from job_helper.infrastructure.database.connection import create_database_engine
from job_helper.infrastructure.database.resumes import PostgresResumeStore
from job_helper.shared.errors import (
    DatabaseRejectedDataError,
    DatabaseUnavailableError,
    ResumeNameTakenError,
)

NOW = datetime(2026, 12, 29, 10, tzinfo=UTC)
CONTENT = MasterCv(
    name="Irene",
    contact={"title": "Developer", "email": "irene@example.com", "a": "last on purpose"},
    sections=(MasterSection("skill-1", "Tools", "Git\nDocker", True),),
    projects=(MasterProject("proj", "API", "note", (MasterBullet("b-1", "España"),)),),
    roles=(MasterRole("role", "Dev", "2023", "Company", "Remote", (MasterBullet("b-2", "x"),)),),
)


def resume(name: str = "Backend CV", **changes) -> Resume:
    return replace(Resume(uuid4(), name, CONTENT, 1, NOW, NOW), **changes)


def test_a_saved_cv_reads_back_the_same(empty_database):
    saved = resume()
    PostgresResumeStore(empty_database).add(saved)

    other_connection = PostgresResumeStore(create_database_engine(_url(empty_database)))
    loaded = other_connection.load(saved.id)

    assert loaded == saved
    assert list(loaded.content.contact) == ["title", "email", "a"]


def test_an_unknown_cv_is_none(empty_database):
    assert PostgresResumeStore(empty_database).load(uuid4()) is None


def test_lists_by_name_whatever_the_capitals(empty_database):
    store = PostgresResumeStore(empty_database)
    for name in ("beta", "Alpha", "Gamma"):
        store.add(resume(name))

    assert [item.name for item in store.list()] == ["Alpha", "beta", "Gamma"]


def test_replaces_only_the_expected_version(empty_database):
    store = PostgresResumeStore(empty_database)
    saved = resume()
    store.add(saved)
    revised = replace(saved, name="Senior CV", version=2)

    assert store.replace(revised, expected_version=1) is True
    assert store.replace(replace(revised, name="Late"), expected_version=1) is False
    assert store.load(saved.id) == revised


def test_two_cvs_cannot_have_the_same_name(empty_database):
    store = PostgresResumeStore(empty_database)
    store.add(resume("Backend CV"))
    other = resume("Other")
    store.add(other)

    with pytest.raises(ResumeNameTakenError) as caught:
        store.add(resume("BACKEND cv"))
    assert caught.value.code == "RESUME_NAME_TAKEN"
    with pytest.raises(ResumeNameTakenError):
        store.replace(replace(other, name="backend cv", version=2), expected_version=1)


def test_a_rejected_write_does_not_show_the_row(empty_database):
    with pytest.raises(DatabaseRejectedDataError) as caught:
        PostgresResumeStore(empty_database).add(resume(version=0))

    assert caught.value.code == "DATABASE_REJECTED_DATA"
    assert caught.value.constraint == "ck_resumes_version_positive"
    assert "irene" not in str(caught.value).lower()
    assert caught.value.__suppress_context__


def test_reports_a_database_that_does_not_answer():
    engine = create_database_engine("postgresql://127.0.0.1:1/job_helper_test")

    with pytest.raises(DatabaseUnavailableError):
        PostgresResumeStore(engine).list()


@pytest.mark.parametrize(
    ("column", "value", "constraint"),
    [
        ("name", "' '", "ck_resumes_name_not_blank"),
        ("name", "E'\\n\\t'", "ck_resumes_name_not_blank"),
        ("content", "'[]'", "ck_resumes_content_is_object"),
        ("version", "0", "ck_resumes_version_positive"),
        ("name", "NULL", None),
        ("content", "NULL", None),
    ],
)
def test_postgres_rejects_bad_data(empty_database, column, value, constraint):
    values = {"name": "'CV'", "content": "'{}'", "version": "1", column: value}
    statement = (
        "INSERT INTO resumes (id, name, content, version, created_at, updated_at) VALUES "
        f"(gen_random_uuid(), {values['name']}, {values['content']}, {values['version']}, "
        "now(), now())"
    )

    with pytest.raises(IntegrityError) as caught, empty_database.begin() as connection:
        connection.execute(text(statement))

    assert caught.value.orig.diag.constraint_name == constraint


def test_postgres_rejects_a_repeated_name(empty_database):
    statement = (
        "INSERT INTO resumes (id, name, content, version, created_at, updated_at) VALUES "
        "(gen_random_uuid(), 'CV', '{}', 1, now(), now()), "
        "(gen_random_uuid(), 'cv', '{}', 1, now(), now())"
    )

    with pytest.raises(IntegrityError) as caught, empty_database.begin() as connection:
        connection.execute(text(statement))

    assert caught.value.orig.diag.constraint_name == "uq_resumes_name"


def _url(engine) -> str:
    return engine.url.render_as_string(hide_password=False)
