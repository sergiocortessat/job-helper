"""The contract file `backend/openapi.json` matches the application."""

import json
from pathlib import Path

from job_helper import main

BACKEND = Path(__file__).resolve().parent.parent
CONTRACT = BACKEND / "openapi.json"
COMMAND = "uv --directory backend run python -m job_helper.main --write-openapi"


def check_contract(written: str, expected: str) -> None:
    assert written == expected, (
        f"backend/openapi.json differs from the application. Write it with: {COMMAND}"
    )


def test_openapi_file_is_up_to_date():
    check_contract(CONTRACT.read_text(encoding="utf-8"), main.openapi_document())


def test_a_different_contract_fails_and_names_the_command():
    changed = main.openapi_document().replace("job-helper API", "job-helper API (changed)")

    try:
        check_contract(changed, main.openapi_document())
    except AssertionError as error:
        assert COMMAND in str(error)
    else:
        raise AssertionError("A different contract must fail the check")


def test_the_command_writes_the_document_without_a_database(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "find_project_root", lambda: tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    assert main.main(["--write-openapi"]) == 0
    assert (tmp_path / "openapi.json").read_text(encoding="utf-8") == main.openapi_document()


def test_the_contract_has_the_profile_routes_and_no_generic_update():
    paths = json.loads(CONTRACT.read_text(encoding="utf-8"))["paths"]

    assert set(paths["/search-profiles"]) == {"get", "post"}
    assert set(paths["/search-profiles/{profile_id}"]) == {"get", "delete"}
    assert set(paths["/search-profiles/{profile_id}/revise"]) == {"post"}
