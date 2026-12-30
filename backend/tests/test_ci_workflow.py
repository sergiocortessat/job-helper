import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT.parent / ".github" / "workflows" / "ci.yml"

QUALITY_COMMANDS = [
    "uv sync --locked",
    "uv run ruff check .",
    "uv run ruff format --check .",
    "uv run pytest",
    "uv run lint-imports",
]

PINNED_REF = re.compile(r"^(v?\d+(\.\d+)*|[0-9a-f]{40})$")


def load_workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def triggers(workflow: dict):
    # PyYAML 1.1 carga la clave «on» como el booleano True.
    return workflow["on"] if "on" in workflow else workflow[True]


def single_job(workflow: dict) -> dict:
    jobs = workflow["jobs"]
    assert len(jobs) == 1
    return next(iter(jobs.values()))


def test_triggers_on_push_and_pull_request():
    events = triggers(load_workflow())
    names = set(events) if isinstance(events, (list, dict)) else {events}
    assert {"push", "pull_request"} <= names


def test_runs_quality_steps_from_lockfile():
    job = single_job(load_workflow())
    assert str(job["runs-on"]).startswith("ubuntu-")
    assert "strategy" not in job

    steps = job["steps"]
    setup_uv = [step for step in steps if step.get("uses", "").startswith("astral-sh/setup-uv@")]
    assert len(setup_uv) == 1

    # Python sale de .python-version: o la acción lo lee de forma explícita,
    # o no fija versión y uv usa el .python-version de `backend/`.
    inputs = setup_uv[0].get("with") or {}
    assert "python-version" not in inputs
    assert inputs.get("python-version-file", ".python-version") == ".python-version"
    assert (ROOT / ".python-version").is_file()

    assert job["defaults"]["run"]["working-directory"] == ROOT.name
    runs = [step["run"].strip() for step in steps if "run" in step]
    assert runs == QUALITY_COMMANDS
    assert steps.index(setup_uv[0]) < next(i for i, step in enumerate(steps) if "run" in step)


def test_postgres_is_the_test_database_of_the_agreed_version():
    job = single_job(load_workflow())
    postgres = job["services"]["postgres"]

    assert re.fullmatch(r"postgres:17\.\d+", postgres["image"])
    assert postgres["env"]["POSTGRES_DB"] == "job_helper_test"
    assert job["env"]["TEST_DATABASE_URL"].endswith("/job_helper_test")
    assert "DATABASE_URL" not in job["env"]


def test_actions_pinned_and_no_secrets():
    workflow = load_workflow()
    uses = [step["uses"] for step in single_job(workflow)["steps"] if "uses" in step]
    assert uses
    for action in uses:
        name, _, ref = action.partition("@")
        assert name and ref, action
        assert ref not in {"main", "master", "latest"}, action
        assert PINNED_REF.match(ref), action

    assert "secrets." not in WORKFLOW.read_text(encoding="utf-8")
    assert workflow["permissions"] == {"contents": "read"}
