import pytest
from fastapi.testclient import TestClient

from job_helper import bootstrap, main
from job_helper.shared.errors import DatabaseNotConfiguredError


def test_serves_only_on_this_machine(monkeypatch):
    served = {}
    monkeypatch.setattr(main, "build_app", lambda: "app")
    monkeypatch.setattr(main.uvicorn, "run", lambda app, **options: served.update(options))

    assert main.main() == 0
    assert served["host"] == "127.0.0.1"


def test_says_what_is_missing_without_a_database_address(monkeypatch, capsys):
    def missing(_root):
        raise DatabaseNotConfiguredError("add it to backend/.env")

    monkeypatch.setattr(main, "load_database_url", missing)

    assert main.main() == 1
    assert "DATABASE_NOT_CONFIGURED" in capsys.readouterr().err


def test_real_app_reaches_postgres(monkeypatch, engine, database_url):
    monkeypatch.setattr(main, "load_database_url", lambda _root: database_url)

    with TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0]) as client:
        assert client.get("/health").json() == {"api": "ok", "database": "ok"}


def test_database_address_comes_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", " postgresql://localhost/job_helper_test ")
    assert bootstrap.load_database_url(tmp_path) == "postgresql://localhost/job_helper_test"

    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(DatabaseNotConfiguredError):
        bootstrap.load_database_url(tmp_path)


def test_no_test_reads_the_real_backend_env(monkeypatch):
    from pathlib import Path

    backend = Path(__file__).resolve().parents[1]
    monkeypatch.setenv("DATABASE_URL", "postgresql://localhost/job_helper_test")

    with pytest.raises(AssertionError, match="backend/.env"):
        bootstrap.load_database_url(backend)


def test_build_app_allows_only_the_web_app_in_cors(monkeypatch):
    from pathlib import Path

    from fastapi.testclient import TestClient

    from job_helper.presentation.api.services import ApiServices

    monkeypatch.setattr(main, "find_project_root", lambda: Path("."))
    monkeypatch.setattr(main, "load_database_url", lambda _root: "postgresql://localhost/x")
    monkeypatch.setattr(
        main,
        "create_api_services",
        lambda _url: ApiServices(
            check_health=lambda: None, resumes=None, profiles=None, offers=None
        ),
    )
    api = TestClient(main.build_app(), base_url="http://127.0.0.1:8000")

    allowed = api.get("/health", headers={"Origin": "http://localhost:3100"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3100"

    refused = api.get("/health", headers={"Origin": "http://127.0.0.1:3100"})
    assert refused.status_code == 403
    assert "access-control-allow-origin" not in refused.headers

    unknown_host = api.get("/health", headers={"Host": "example.com"})
    assert unknown_host.status_code == 400
