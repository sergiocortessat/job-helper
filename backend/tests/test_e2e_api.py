"""The API for the end-to-end tests refuses other databases before it connects."""

import sys
from contextlib import AbstractContextManager, nullcontext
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


class _NoEngine:
    """Stands in for the engine of the end-to-end database. Its rebuild is faked too."""

    def connect(self) -> AbstractContextManager[None]:
        return nullcontext()

    def dispose(self) -> None:
        return None


def test_the_end_to_end_api_starts_with_fake_sources_and_no_real_one(monkeypatch):
    monkeypatch.setenv("E2E_DATABASE_URL", "postgresql://localhost/job_helper_e2e")
    monkeypatch.setattr(e2e_api, "create_database_engine", lambda url: _NoEngine())
    monkeypatch.setattr(e2e_api, "rebuild_database", lambda *args, **kwargs: None)
    monkeypatch.setattr(e2e_api, "_save_closed_offer", lambda engine: None)
    served = []
    monkeypatch.setattr(e2e_api.uvicorn, "run", lambda app, **kwargs: served.append(app))
    built = {}
    real_create = e2e_api.create_api_services

    def recording(url, **kwargs):
        built.update(kwargs)
        return real_create(url, **kwargs)

    monkeypatch.setattr(e2e_api, "create_api_services", recording)

    assert e2e_api.main() == 0

    fetchers = built["fetchers"]
    assert set(fetchers) == {"jobicy", "himalayas"}
    assert all(isinstance(fetcher, e2e_api._EmptySource) for fetcher in fetchers.values())
    assert len(served) == 1
    for fetcher in fetchers.values():
        assert list(fetcher.fetch((), None)) == []


def test_the_end_to_end_api_module_names_no_real_source():
    source = (TESTS_DIR / "e2e_api.py").read_text(encoding="utf-8")

    assert "Himalayas" not in source
    assert "Jobicy" not in source
    assert "create_offer_fetchers" not in source
