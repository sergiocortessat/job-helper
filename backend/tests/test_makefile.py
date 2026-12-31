"""Each root check covers both the backend and the frontend, and the documents name them."""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

BACKEND_PART = {
    "lint": "ruff check .",
    "format": "ruff format --check .",
    "boundaries": "lint-imports",
    "test": "pytest",
}
FRONTEND_PART = {
    "lint": "run lint",
    "format": "run format",
    "boundaries": "run boundaries",
    "test": "run test",
}


def dry_run(target: str) -> str:
    result = subprocess.run(
        ["make", "-n", target], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return result.stdout


@pytest.mark.parametrize("target", sorted(BACKEND_PART))
def test_each_check_runs_both_parts(target):
    commands = dry_run(target)

    assert BACKEND_PART[target] in commands
    assert FRONTEND_PART[target] in commands


def test_documents_name_the_make_targets():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    architecture = (ROOT / "docs/ARCHITECTURE.md").read_text(encoding="utf-8")

    # The labels of AGENTS.md stay in Spanish: checks.mjs reads these exact lines.
    for label, target in (
        ("Instalar", "install"),
        ("Lint", "lint"),
        ("Formato", "format"),
        ("Tests", "test"),
    ):
        assert f"- {label}: `make {target}`" in agents
    assert re.search(r"^- Comando: `make boundaries`$", architecture, re.MULTILINE)
