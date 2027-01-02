"""The CV routes with the real database, as the person uses them."""

import logging
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from job_helper import main

EXAMPLE = Path(__file__).resolve().parent.parent / "templates" / "master_cv.example.md"


@pytest.fixture
def new_client(empty_database, database_url, monkeypatch, api_engines):
    """Each call starts the API again, as after a restart."""
    monkeypatch.setattr(main, "load_database_url", lambda _root: database_url)
    return lambda: TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0])


def preview(client) -> dict:
    response = client.post(
        "/resumes/import-preview", files={"file": ("cv.md", EXAMPLE.read_bytes())}
    )
    assert response.status_code == 200, response.text
    return response.json()


def save(client, name="Backend CV") -> dict:
    response = client.post("/resumes", json={"name": name, "content": preview(client)})
    assert response.status_code == 201, response.text
    return response.json()


def edit(saved: dict, content: dict) -> dict:
    return {"version": saved["version"], "name": saved["name"], "content": content}


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_preview_saves_nothing(new_client):
    client = new_client()

    assert preview(client)["full_name"] == "Irene Valdecasas Mur"
    assert client.get("/resumes").json() == []


def test_import_save_edit_restart_and_read(new_client):
    client = new_client()
    saved = save(client)
    content = deepcopy(saved["content"])
    bullets = content["roles"][0]["bullets"]
    old_ids = [bullet["id"] for bullet in bullets]
    bullets.reverse()
    bullets[0]["text"] = "Moved the emails to queues"
    bullets.append({"text": "Added a new bullet"})

    revised = client.post(f"/resumes/{saved['id']}/revise", json=edit(saved, content))

    assert revised.status_code == 200, revised.text
    new_bullets = revised.json()["content"]["roles"][0]["bullets"]
    assert [bullet["id"] for bullet in new_bullets[:2]] == old_ids[::-1]
    assert new_bullets[2]["id"].startswith("bullet-")
    assert revised.json()["version"] == 2

    after_restart = new_client()
    assert after_restart.get(f"/resumes/{saved['id']}").json() == revised.json()
    assert [item["name"] for item in after_restart.get("/resumes").json()] == ["Backend CV"]


def test_an_old_version_does_not_overwrite(new_client):
    client = new_client()
    saved = save(client)
    path = f"/resumes/{saved['id']}/revise"
    client.post(path, json=edit(saved, saved["content"]))

    response = client.post(path, json=edit(saved, saved["content"]))

    assert (response.status_code, error_code(response)) == (409, "RESUME_CHANGED")


def test_a_repeated_name_is_a_conflict(new_client):
    client = new_client()
    save(client)

    response = client.post("/resumes", json={"name": "backend cv", "content": preview(client)})

    assert (response.status_code, error_code(response)) == (409, "RESUME_NAME_TAKEN")


def test_a_missing_cv_is_not_found(new_client):
    response = new_client().get(f"/resumes/{uuid4()}")

    assert (response.status_code, error_code(response)) == (404, "RESUME_NOT_FOUND")


def test_a_file_that_is_not_a_cv_is_rejected(new_client):
    response = new_client().post("/resumes/import-preview", files={"file": ("x.md", b"hello")})

    assert (response.status_code, error_code(response)) == (422, "INVALID_RESUME_FILE")


def test_an_unknown_id_is_rejected_with_its_place(new_client):
    client = new_client()
    saved = save(client)
    saved["content"]["projects"][0]["id"] = "another"

    response = client.post(f"/resumes/{saved['id']}/revise", json=edit(saved, saved["content"]))

    assert (response.status_code, error_code(response)) == (422, "INVALID_RESUME")
    assert response.json()["error"]["details"][0]["field"] == "projects.0.id"


def _remove_roles(content):
    del content["roles"]


def _misspell_bullets(content):
    content["roles"][0]["bulets"] = []


def _add_null_character(content):
    content["full_name"] = "private-text\x00"


@pytest.mark.parametrize("change", [_remove_roles, _misspell_bullets, _add_null_character])
def test_a_mistake_in_the_request_changes_nothing(new_client, change):
    client = new_client()
    saved = save(client)
    content = deepcopy(saved["content"])
    change(content)

    response = client.post(f"/resumes/{saved['id']}/revise", json=edit(saved, content))

    assert (response.status_code, error_code(response)) == (422, "INVALID_REQUEST")
    assert "private-text" not in response.text
    assert client.get(f"/resumes/{saved['id']}").json() == saved


UNREACHABLE_DATABASE = "postgresql://127.0.0.1:1/job_helper_test"
DELETE_MARKER = "private-marker-6120"


def test_a_cv_is_deleted_with_204_and_no_body_then_not_found(new_client):
    client = new_client()
    saved = save(client)
    path = f"/resumes/{saved['id']}"

    response = client.delete(path, params={"version": saved["version"]})

    assert response.status_code == 204
    assert response.content == b""
    after = client.get(path)
    assert after.status_code == 404
    assert error_code(after) == "RESUME_NOT_FOUND"
    assert client.get("/resumes").json() == []


def test_a_missing_cv_is_not_found_and_an_old_version_is_changed(new_client):
    client = new_client()
    saved = save(client)
    path = f"/resumes/{saved['id']}"
    revised = client.post(f"{path}/revise", json=edit(saved, saved["content"]))
    assert revised.status_code == 200, revised.text

    old = client.delete(path, params={"version": saved["version"]})
    missing = client.delete(f"/resumes/{uuid4()}", params={"version": 1})

    assert (old.status_code, error_code(old)) == (409, "RESUME_CHANGED")
    assert (missing.status_code, error_code(missing)) == (404, "RESUME_NOT_FOUND")
    assert client.get(path).json() == revised.json()


@pytest.mark.parametrize("query", [{}, {"version": "first"}], ids=["no version", "not a number"])
def test_a_delete_without_a_valid_version_is_invalid_and_changes_nothing(new_client, query):
    client = new_client()
    saved = save(client)
    path = f"/resumes/{saved['id']}"

    response = client.delete(path, params=query)

    assert response.status_code == 422
    assert error_code(response) == "INVALID_REQUEST"
    assert client.get(path).json() == saved


def test_a_delete_with_a_bad_id_is_invalid(new_client):
    client = new_client()
    saved = save(client)

    response = client.delete("/resumes/not-an-id", params={"version": 1})

    assert response.status_code == 422
    assert error_code(response) == "INVALID_REQUEST"
    assert client.get(f"/resumes/{saved['id']}").json() == saved


def test_a_delete_without_a_database_answers_503(monkeypatch):
    monkeypatch.setattr(main, "load_database_url", lambda _root: UNREACHABLE_DATABASE)
    client = TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0])

    response = client.delete(f"/resumes/{uuid4()}", params={"version": 1})

    assert response.status_code == 503
    assert error_code(response) == "DATABASE_UNAVAILABLE"


def test_no_delete_error_or_log_repeats_the_name_of_the_cv(new_client, caplog):
    client = new_client()
    saved = save(client, name=f"CV {DELETE_MARKER}")
    path = f"/resumes/{saved['id']}"
    client.post(f"{path}/revise", json=edit(saved, saved["content"]))

    with caplog.at_level(logging.DEBUG):
        responses = [
            client.delete(path, params={"version": saved["version"]}),
            client.delete(f"/resumes/{uuid4()}", params={"version": 1}),
            client.delete(path, params={"version": 9}),
        ]

    assert [r.status_code for r in responses] == [409, 404, 409]
    assert all(DELETE_MARKER not in r.text for r in responses)
    assert DELETE_MARKER not in caplog.text
