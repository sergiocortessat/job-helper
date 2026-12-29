import pytest
from database_guard import DEFAULT_TEST_DATABASE_URL, read_test_database_url


def test_uses_the_test_database_by_default():
    assert read_test_database_url({}) == DEFAULT_TEST_DATABASE_URL


def test_ignores_the_real_database():
    environ = {"DATABASE_URL": "postgresql://localhost/job_helper"}

    assert read_test_database_url(environ) == DEFAULT_TEST_DATABASE_URL


@pytest.mark.parametrize("name", ["job_helper", "postgres", "job_helper_test_2", ""])
def test_refuses_any_other_database(name):
    with pytest.raises(RuntimeError, match="only run against job_helper_test"):
        read_test_database_url({"TEST_DATABASE_URL": f"postgresql://localhost/{name}"})
