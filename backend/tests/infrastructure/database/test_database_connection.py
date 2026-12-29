import pytest

from job_helper.infrastructure.database.connection import PostgresProbe, create_database_engine
from job_helper.shared.errors import DatabaseNotConfiguredError, DatabaseUnavailableError

CLOSED_PORT_URL = "postgresql://someone:secret-word@127.0.0.1:1/job_helper_test"


def test_probe_passes_when_postgres_answers(engine):
    PostgresProbe(engine).check()


def test_probe_reports_a_database_that_does_not_answer():
    with pytest.raises(DatabaseUnavailableError) as caught:
        PostgresProbe(create_database_engine(CLOSED_PORT_URL)).check()

    assert caught.value.code == "DATABASE_UNAVAILABLE"
    assert caught.value.__cause__ is not None
    assert "secret-word" not in str(caught.value)


@pytest.mark.parametrize(
    "url", ["not an address", "sqlite:///file.db", "postgresql://u:secret-word@host:secret-word/x"]
)
def test_rejects_an_address_that_is_not_postgres(url):
    with pytest.raises(DatabaseNotConfiguredError) as caught:
        create_database_engine(url)

    assert caught.value.code == "DATABASE_NOT_CONFIGURED"
    assert "secret-word" not in str(caught.value)
    assert caught.value.__cause__ is None


def test_engine_uses_psycopg_and_hides_the_values():
    engine = create_database_engine("postgresql://localhost/job_helper_test")

    assert engine.url.drivername == "postgresql+psycopg"
    assert engine.hide_parameters is True
