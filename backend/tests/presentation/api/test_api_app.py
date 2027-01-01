import re

import pytest
from fastapi.testclient import TestClient

from job_helper.presentation.api.app import create_app
from job_helper.presentation.api.services import ApiServices
from job_helper.shared.errors import DatabaseUnavailableError

OWN_ORIGIN = "http://127.0.0.1:8000"


def client(check_health=lambda: None) -> TestClient:
    app = create_app(
        ApiServices(check_health=check_health, resumes=None, profiles=None, offers=None),
        allowed_origins=[OWN_ORIGIN],
    )

    @app.get("/numbers/{number}")
    def read_number(number: int) -> int:
        return number

    return TestClient(app, base_url=OWN_ORIGIN, raise_server_exceptions=False)


def failing(error: Exception):
    def check() -> None:
        raise error

    return check


def test_health_says_ok_for_each_part():
    response = client().get("/health")

    assert response.status_code == 200
    assert response.json() == {"api": "ok", "database": "ok"}


def test_health_reports_a_database_that_does_not_answer():
    response = client(failing(DatabaseUnavailableError())).get("/health")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_unexpected_failure_says_nothing_about_the_inside():
    response = client(failing(RuntimeError("private text"))).get("/health")

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "private text" not in response.text


def test_invalid_request_does_not_repeat_what_was_sent():
    response = client().get("/numbers/private-text")

    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "INVALID_REQUEST"
    assert [detail["field"] for detail in error["details"]] == ["path.number"]
    assert "private-text" not in response.text


@pytest.mark.parametrize(
    ("method", "path", "status", "code"),
    [("GET", "/missing", 404, "NOT_FOUND"), ("POST", "/health", 405, "METHOD_NOT_ALLOWED")],
)
def test_http_errors_have_the_same_shape(method, path, status, code):
    response = client().request(method, path)

    assert response.status_code == status
    assert response.json()["error"]["code"] == code


@pytest.mark.parametrize("origin", ["https://example.com", "http://127.0.0.1:9999", "null"])
def test_rejects_another_website_before_running_anything(origin):
    calls = []
    response = client(lambda: calls.append(1)).get("/health", headers={"Origin": origin})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"
    assert calls == []


def test_accepts_its_own_documentation_page():
    assert client().get("/health", headers={"Origin": OWN_ORIGIN}).status_code == 200


def test_rejects_an_unknown_host_name():
    assert client().get("/health", headers={"Host": "example.com"}).status_code == 400


def test_documentation_page_loads_nothing_from_outside():
    api = client()
    page = api.get("/docs").text
    addresses = re.findall(r"""(?:src|href)="([^"]+)\"""", page)

    assert len(addresses) == 3
    for address in addresses:
        assert address.startswith("/"), address
        assert api.get(address).status_code == 200
    assert "https://" not in page
    assert api.get("/redoc").status_code == 404
