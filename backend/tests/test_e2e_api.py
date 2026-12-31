"""The API for the end-to-end tests refuses other databases before it connects."""

import sys
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS_DIR))

import e2e_api  # noqa: E402


def _refuse_connections(url):
    raise AssertionError(f"connected to {url}")


@pytest.mark.parametrize(
    "address",
    ["postgresql://localhost/job_helper", "postgresql://localhost/job_helper_test"],
)
def test_refuses_the_real_and_test_databases_before_connecting(monkeypatch, address):
    monkeypatch.setenv("E2E_DATABASE_URL", address)
    monkeypatch.setattr(e2e_api, "create_database_engine", _refuse_connections)

    with pytest.raises(RuntimeError, match="job_helper_e2e"):
        e2e_api.main()


def test_refuses_a_parameter_that_replaces_the_database(monkeypatch):
    monkeypatch.setenv(
        "E2E_DATABASE_URL", "postgresql://localhost/job_helper_e2e?dbname=job_helper"
    )
    monkeypatch.setattr(e2e_api, "create_database_engine", _refuse_connections)

    with pytest.raises(RuntimeError, match="does not accept parameters"):
        e2e_api.main()


def test_ignores_the_real_database_address(monkeypatch):
    monkeypatch.delenv("E2E_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/job_helper")
    seen = []

    def stop(url):
        seen.append(url)
        raise RuntimeError("stop here")

    monkeypatch.setattr(e2e_api, "create_database_engine", stop)

    with pytest.raises(RuntimeError, match="stop here"):
        e2e_api.main()
    assert seen == ["postgresql://localhost/job_helper_e2e"]


def test_never_loads_the_environment_file():
    source = (TESTS_DIR / "e2e_api.py").read_text(encoding="utf-8")

    assert "load_database_url" not in source
    assert "build_app" not in source
    assert "dotenv" not in source
    assert "/.env" not in source
