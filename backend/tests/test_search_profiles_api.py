"""The search profile routes with the real database, as the person uses them."""

import logging
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from job_helper import main

EXAMPLE = Path(__file__).resolve().parent.parent / "templates" / "master_cv.example.md"
MARKER = "private-marker-7431"


@pytest.fixture
def new_client(empty_database, database_url, monkeypatch):
    """Each call starts the API again, as after a restart."""
    monkeypatch.setattr(main, "load_database_url", lambda _root: database_url)
    return lambda: TestClient(main.build_app(), base_url=main.OWN_ORIGINS[0])


@pytest.fixture
def cv_id(new_client) -> str:
    client = new_client()
    preview = client.post(
        "/resumes/import-preview", files={"file": ("cv.md", EXAMPLE.read_bytes())}
    ).json()
    saved = client.post("/resumes", json={"name": "Backend CV", "content": preview})
    assert saved.status_code == 201, saved.text
    return saved.json()["id"]


def save_body(cv: str, name: str = "Backend", **changes) -> dict:
    body = {
        "name": name,
        "resume_id": cv,
        "work_country": "ES",
        "job_titles": [{"title": "Backend developer", "synonyms": ["Backend engineer"]}],
        "filters": {
            "excluded_title_words": ["junior"],
            "excluded_description_words": [],
            "excluded_technologies": ["PHP"],
            "excluded_seniority": [],
            "excluded_companies": [],
            "excluded_sectors": [],
            "excluded_contract_types": [],
            "accepted_languages": ["en"],
            "workplace": ["remote"],
            "max_offer_age_days": 30,
        },
        "search_areas": {"worldwide": False, "regions": ["europe"], "countries": []},
        "looking_for": "Remote Python jobs\nNo consulting",
    }
    body.update(changes)
    return body


def revise_body(saved: dict, **changes) -> dict:
    """The whole profile as it was read, with the version it started from."""
    body = {
        "version": saved["version"],
        "name": saved["name"],
        "resume_id": saved["resume_id"],
        "work_country": saved["work_country"],
        "job_titles": deepcopy(saved["job_titles"]),
        "filters": deepcopy(saved["filters"]),
        "search_areas": deepcopy(saved["search_areas"]),
        "looking_for": saved["looking_for"],
    }
    body.update(changes)
    return body


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_two_profiles_are_saved_and_read_back(new_client, cv_id):
    client = new_client()
    first = client.post("/search-profiles", json=save_body(cv_id, "Backend"))
    second = client.post(
        "/search-profiles",
        json={
            "name": "Data",
            "resume_id": cv_id,
            "work_country": "ES",
            "job_titles": [{"title": "Data analyst"}],
        },
    )

    assert (first.status_code, second.status_code) == (201, 201), second.text
    assert (first.json()["version"], second.json()["version"]) == (1, 1)
    assert first.json()["job_titles"][0]["synonyms"] == ["Backend engineer"]
    assert second.json()["job_titles"] == [{"title": "Data analyst", "synonyms": []}]
    assert second.json()["search_areas"] == {
        "worldwide": False,
        "regions": ["europe"],
        "countries": [],
    }
    assert second.json()["looking_for"] == ""
    assert client.get(f"/search-profiles/{first.json()['id']}").json() == first.json()


def test_edit_restart_and_read(new_client, cv_id):
    client = new_client()
    saved = client.post("/search-profiles", json=save_body(cv_id)).json()
    body = revise_body(saved, looking_for="Remote, in English")
    body["filters"]["max_offer_age_days"] = None

    revised = client.post(f"/search-profiles/{saved['id']}/revise", json=body)

    assert revised.status_code == 200, revised.text
    assert revised.json()["version"] == 2
    assert revised.json()["id"] == saved["id"]
    assert revised.json()["created_at"] == saved["created_at"]
    after_restart = new_client()
    assert after_restart.get(f"/search-profiles/{saved['id']}").json() == revised.json()
    assert [item["name"] for item in after_restart.get("/search-profiles").json()] == ["Backend"]


def test_the_same_edit_repeated_is_a_conflict(new_client, cv_id):
    client = new_client()
    saved = client.post("/search-profiles", json=save_body(cv_id)).json()
    path = f"/search-profiles/{saved['id']}/revise"
    body = revise_body(saved, looking_for="Once")
    assert client.post(path, json=body).status_code == 200

    response = client.post(path, json=body)

    assert (response.status_code, error_code(response)) == (409, "SEARCH_PROFILE_CHANGED")
    assert client.get(f"/search-profiles/{saved['id']}").json()["version"] == 2


def test_an_invalid_profile_names_the_field(new_client, cv_id):
    client = new_client()

    empty_titles = client.post("/search-profiles", json=save_body(cv_id, job_titles=[]))
    unknown_code = client.post("/search-profiles", json=save_body(cv_id, work_country="UK"))
    missing_cv = client.post("/search-profiles", json=save_body(str(uuid4())))
    no_area = client.post(
        "/search-profiles",
        json=save_body(
            cv_id,
            search_areas={"worldwide": False, "regions": [], "countries": []},
        ),
    )

    assert (empty_titles.status_code, error_code(empty_titles)) == (
        422,
        "INVALID_SEARCH_PROFILE",
    )
    assert empty_titles.json()["error"]["details"][0]["field"] == "job_titles"
    assert unknown_code.json()["error"]["details"][0]["field"] == "work_country"
    assert missing_cv.json()["error"]["code"] == "INVALID_SEARCH_PROFILE"
    assert missing_cv.json()["error"]["details"][0]["field"] == "resume_id"
    assert no_area.json()["error"]["details"][0]["field"] == "search_areas"


def test_a_blank_title_is_rejected_without_repeating_it(new_client, cv_id):
    body = save_body(cv_id, job_titles=[{"title": "   ", "synonyms": []}])

    response = new_client().post("/search-profiles", json=body)

    assert (response.status_code, error_code(response)) == (422, "INVALID_SEARCH_PROFILE")
    assert response.json()["error"]["details"][0]["field"] == "job_titles.0.title"


def _remove_looking_for(body):
    del body["looking_for"]


def _remove_filters(body):
    del body["filters"]


def _remove_workplace(body):
    del body["filters"]["workplace"]


def _remove_areas(body):
    del body["search_areas"]


def _remove_countries(body):
    del body["search_areas"]["countries"]


def _remove_synonyms(body):
    del body["job_titles"][0]["synonyms"]


def _misspell_filter(body):
    body["filters"]["excluded_title_word"] = body["filters"].pop("excluded_title_words")


def _add_unknown_top_level(body):
    body["salary"] = MARKER


def _add_unknown_in_job_title(body):
    body["job_titles"][0]["level"] = MARKER


def _add_unknown_in_areas(body):
    body["search_areas"]["cities"] = [MARKER]


def _add_null_character(body):
    body["looking_for"] = f"{MARKER}\x00"


CHANGES = [
    _remove_looking_for,
    _remove_filters,
    _remove_workplace,
    _remove_areas,
    _remove_countries,
    _remove_synonyms,
    _misspell_filter,
    _add_unknown_top_level,
    _add_unknown_in_job_title,
    _add_unknown_in_areas,
    _add_null_character,
]


@pytest.mark.parametrize("change", CHANGES)
def test_a_mistake_in_a_revision_changes_nothing(new_client, cv_id, change, caplog):
    client = new_client()
    saved = client.post("/search-profiles", json=save_body(cv_id)).json()
    body = revise_body(saved)
    change(body)

    with caplog.at_level(logging.DEBUG):
        response = client.post(f"/search-profiles/{saved['id']}/revise", json=body)

    assert (response.status_code, error_code(response)) == (422, "INVALID_REQUEST")
    assert MARKER not in response.text
    assert MARKER not in caplog.text
    assert client.get(f"/search-profiles/{saved['id']}").json() == saved


@pytest.mark.parametrize("change", CHANGES[7:])
def test_a_mistake_in_a_new_profile_is_rejected(new_client, cv_id, change, caplog):
    body = save_body(cv_id)
    change(body)

    with caplog.at_level(logging.DEBUG):
        response = new_client().post("/search-profiles", json=body)

    assert (response.status_code, error_code(response)) == (422, "INVALID_REQUEST")
    assert MARKER not in response.text
    assert MARKER not in caplog.text


def test_a_repeated_name_and_an_unknown_profile(new_client, cv_id):
    client = new_client()
    client.post("/search-profiles", json=save_body(cv_id, "Backend"))

    repeated = client.post("/search-profiles", json=save_body(cv_id, "backend"))
    unknown = client.get(f"/search-profiles/{uuid4()}")

    assert (repeated.status_code, error_code(repeated)) == (409, "SEARCH_PROFILE_NAME_TAKEN")
    assert (unknown.status_code, error_code(unknown)) == (404, "SEARCH_PROFILE_NOT_FOUND")


def test_renaming_to_another_name_changes_nothing_but_capitals_work(new_client, cv_id):
    client = new_client()
    backend = client.post("/search-profiles", json=save_body(cv_id, "Backend")).json()
    data = client.post("/search-profiles", json=save_body(cv_id, "Data")).json()
    path = f"/search-profiles/{data['id']}/revise"

    taken = client.post(path, json=revise_body(data, name="BACKEND"))
    capitals = client.post(
        f"/search-profiles/{backend['id']}/revise",
        json=revise_body(backend, name="backend"),
    )

    assert (taken.status_code, error_code(taken)) == (409, "SEARCH_PROFILE_NAME_TAKEN")
    assert client.get(f"/search-profiles/{data['id']}").json()["name"] == "Data"
    assert (capitals.status_code, capitals.json()["name"]) == (200, "backend")


def test_profiles_can_share_a_cv(new_client, cv_id):
    client = new_client()

    first = client.post("/search-profiles", json=save_body(cv_id, "Backend"))
    second = client.post("/search-profiles", json=save_body(cv_id, "Data"))

    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json()["resume_id"] == second.json()["resume_id"] == cv_id


def test_looking_for_keeps_its_line_breaks(new_client, cv_id):
    saved = new_client().post("/search-profiles", json=save_body(cv_id)).json()

    assert saved["looking_for"] == "Remote Python jobs\nNo consulting"


def test_the_profile_has_no_generic_update_or_delete(new_client, cv_id):
    client = new_client()
    saved = client.post("/search-profiles", json=save_body(cv_id)).json()
    path = f"/search-profiles/{saved['id']}"

    statuses = [
        client.put(path, json=save_body(cv_id)).status_code,
        client.patch(path, json={"name": "Other"}).status_code,
        client.delete(path).status_code,
    ]

    assert statuses == [405, 405, 405]
    assert client.get(path).json() == saved


def test_no_error_response_or_log_repeats_the_data_sent(new_client, cv_id, caplog):
    client = new_client()
    rejected = [
        save_body(cv_id, job_titles=[{"title": MARKER, "synonyms": []}], work_country="UK"),
        save_body(cv_id, filters=_filters_with(workplace=[MARKER])),
        save_body(str(uuid4()), job_titles=[{"title": " ", "synonyms": [MARKER]}]),
        save_body(cv_id, name=MARKER * 30),
    ]

    with caplog.at_level(logging.DEBUG):
        responses = [client.post("/search-profiles", json=body) for body in rejected]

    assert [r.status_code for r in responses] == [422, 422, 422, 422]
    assert all(MARKER not in r.text for r in responses)
    assert MARKER not in caplog.text


def _filters_with(**changes) -> dict:
    filters = save_body("unused")["filters"]
    filters.update(changes)
    return filters


def test_the_work_country_may_be_left_out_or_null_when_creating(new_client, cv_id):
    client = new_client()
    body_without_key = save_body(cv_id, "Without")
    del body_without_key["work_country"]

    without_key = client.post("/search-profiles", json=body_without_key)
    with_null = client.post("/search-profiles", json=save_body(cv_id, "Null", work_country=None))

    assert (without_key.status_code, with_null.status_code) == (201, 201), with_null.text
    assert without_key.json()["work_country"] is None
    assert with_null.json()["work_country"] is None
    assert (
        new_client().get(f"/search-profiles/{with_null.json()['id']}").json()["work_country"]
        is None
    )


def test_the_work_country_can_be_revised_to_null_and_back(new_client, cv_id):
    client = new_client()
    saved = client.post("/search-profiles", json=save_body(cv_id)).json()

    cleared = client.post(
        f"/search-profiles/{saved['id']}/revise", json=revise_body(saved, work_country=None)
    )
    restored = client.post(
        f"/search-profiles/{saved['id']}/revise",
        json=revise_body(cleared.json(), work_country="PL"),
    )

    assert (cleared.status_code, restored.status_code) == (200, 200), cleared.text
    assert cleared.json()["work_country"] is None
    assert client.get(f"/search-profiles/{saved['id']}").json()["work_country"] == "PL"
    assert restored.json()["version"] == 3


def test_an_empty_text_is_an_error_on_the_work_country(new_client, cv_id):
    response = new_client().post("/search-profiles", json=save_body(cv_id, work_country=""))

    assert (response.status_code, error_code(response)) == (422, "INVALID_SEARCH_PROFILE")
    assert response.json()["error"]["details"][0]["field"] == "work_country"


def test_a_revision_without_the_work_country_is_an_error(new_client, cv_id):
    client = new_client()
    saved = client.post("/search-profiles", json=save_body(cv_id)).json()
    body = revise_body(saved)
    del body["work_country"]

    response = client.post(f"/search-profiles/{saved['id']}/revise", json=body)

    assert (response.status_code, error_code(response)) == (422, "INVALID_REQUEST")
    assert client.get(f"/search-profiles/{saved['id']}").json() == saved
