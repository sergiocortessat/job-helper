import pytest
from database_guard import (
    DEFAULT_E2E_DATABASE_URL,
    DEFAULT_TEST_DATABASE_URL,
    read_e2e_database_url,
    read_test_database_url,
)


def test_uses_the_test_database_by_default():
    assert read_test_database_url({}) == DEFAULT_TEST_DATABASE_URL


def test_ignores_the_real_database():
    environ = {"DATABASE_URL": "postgresql://localhost/job_helper"}

    assert read_test_database_url(environ) == DEFAULT_TEST_DATABASE_URL


@pytest.mark.parametrize("name", ["job_helper", "postgres", "job_helper_test_2", ""])
def test_refuses_any_other_database(name):
    with pytest.raises(RuntimeError, match="only run against job_helper_test"):
        read_test_database_url({"TEST_DATABASE_URL": f"postgresql://localhost/{name}"})


def test_e2e_uses_its_own_database_by_default():
    assert read_e2e_database_url({}) == DEFAULT_E2E_DATABASE_URL


def test_e2e_ignores_the_real_database():
    environ = {"DATABASE_URL": "postgresql://localhost/job_helper"}

    assert read_e2e_database_url(environ) == DEFAULT_E2E_DATABASE_URL


@pytest.mark.parametrize("name", ["job_helper", "job_helper_test", "postgres", ""])
def test_e2e_refuses_any_other_database(name):
    with pytest.raises(RuntimeError, match="only run against job_helper_e2e"):
        read_e2e_database_url({"E2E_DATABASE_URL": f"postgresql://localhost/{name}"})


@pytest.mark.parametrize(
    "address",
    [
        "postgresql://localhost/job_helper_e2e?dbname=job_helper",
        "postgresql://localhost/job_helper_e2e?host=/tmp",
    ],
)
def test_e2e_refuses_any_parameter_after_the_question_mark(address):
    with pytest.raises(RuntimeError, match="does not accept parameters"):
        read_e2e_database_url({"E2E_DATABASE_URL": address})
