"""The web app may call the API from its own address, and from no other."""

import pytest
from fastapi.testclient import TestClient

from job_helper.presentation.api.app import create_app
from job_helper.presentation.api.services import ApiServices
from job_helper.shared.errors import DatabaseUnavailableError

API_ORIGIN = "http://127.0.0.1:8000"
WEB_ORIGIN = "http://localhost:3100"


def client(check_health=lambda: None) -> TestClient:
    app = create_app(
        ApiServices(check_health=check_health, resumes=None, profiles=None, offers=None),
        allowed_origins=[API_ORIGIN],
        web_origins=[WEB_ORIGIN],
    )
    return TestClient(app, base_url=API_ORIGIN, raise_server_exceptions=False)


def failing(error: Exception):
    def check() -> None:
        raise error

    return check


def preflight(origin: str):
    return {
        "Origin": origin,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "Content-Type",
    }


def test_web_app_origin_gets_cors_headers_on_a_simple_request():
    response = client().get("/health", headers={"Origin": WEB_ORIGIN})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == WEB_ORIGIN
    assert "access-control-allow-credentials" not in response.headers


def test_web_app_origin_gets_cors_headers_on_a_preflight():
    response = client().options("/health", headers=preflight(WEB_ORIGIN))

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == WEB_ORIGIN
    assert "GET" in response.headers["access-control-allow-methods"]


def test_web_app_origin_gets_cors_headers_on_a_503():
    response = client(failing(DatabaseUnavailableError())).get(
        "/health", headers={"Origin": WEB_ORIGIN}
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert response.headers["access-control-allow-origin"] == WEB_ORIGIN


def test_web_app_origin_gets_cors_headers_on_a_500():
    response = client(failing(RuntimeError("private text"))).get(
        "/health", headers={"Origin": WEB_ORIGIN}
    )

    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert response.headers["access-control-allow-origin"] == WEB_ORIGIN
    assert "private text" not in response.text


def test_500_without_an_origin_gets_no_cors_header():
    response = client(failing(RuntimeError("boom"))).get("/health")

    assert response.status_code == 500
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize(
    "origin",
    [
        "null",
        "https://localhost:3100",
        "http://localhost:3101",
        "http://localhost:31000",
        "http://localhost:3100.example.com",
        "http://evil-localhost:3100",
        "http://localhost",
        "http://127.0.0.1:3100",
        "https://example.com",
    ],
)
def test_other_origins_are_refused_on_simple_requests_and_preflights(origin):
    calls = []
    api = client(lambda: calls.append(1))

    simple = api.get("/health", headers={"Origin": origin})
    assert simple.status_code == 403
    assert simple.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"
    assert "access-control-allow-origin" not in simple.headers

    checked = api.options("/health", headers=preflight(origin))
    assert checked.status_code == 403
    assert checked.json()["error"]["code"] == "ORIGIN_NOT_ALLOWED"
    assert "access-control-allow-origin" not in checked.headers

    assert calls == []


def test_refused_origin_gets_no_cors_header_even_on_a_500():
    response = client(failing(RuntimeError("boom"))).get(
        "/health", headers={"Origin": "https://example.com"}
    )

    assert response.status_code == 403
    assert "access-control-allow-origin" not in response.headers


def test_no_wildcard_and_no_credentials_in_cors():
    api = client()
    response = api.get("/health", headers={"Origin": WEB_ORIGIN})

    assert response.headers["access-control-allow-origin"] != "*"
    assert "access-control-allow-credentials" not in response.headers


def test_unknown_host_is_refused_even_with_the_web_origin():
    response = client().get("/health", headers={"Origin": WEB_ORIGIN, "Host": "example.com"})

    assert response.status_code == 400


def test_web_app_origin_may_preflight_a_delete_and_another_website_may_not():
    request = {"Access-Control-Request-Method": "DELETE"}

    allowed = client().options("/resumes/x", headers={"Origin": WEB_ORIGIN, **request})
    refused = client().options("/resumes/x", headers={"Origin": "http://127.0.0.1:3100", **request})

    assert allowed.status_code == 200
    assert "DELETE" in allowed.headers["access-control-allow-methods"]
    assert refused.status_code == 403
    assert "access-control-allow-origin" not in refused.headers
