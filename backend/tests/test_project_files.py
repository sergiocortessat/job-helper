import re
import subprocess
import tomllib
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT.parent

PERSONAL_PATHS = [
    ".env",
    "config/profile.md",
    "config/criteria.yaml",
    "data/",
    "data/jobs.json",
    ".venv/",
    "__pycache__/",
    "src/job_helper/__pycache__/module.cpython-312.pyc",
    ".pytest_cache/",
    ".ruff_cache/",
    ".ipynb_checkpoints/",
]

SHARED_PATHS = [
    ".env.example",
    "templates/profile.example.md",
    "templates/criteria.example.yaml",
    "templates/master_cv.example.md",
    "templates/cv_template.example.tex",
    "templates/cover_letter_template.example.md",
]

PLAYWRIGHT_LAUNCH = re.compile(r"\.\s*(launch|launch_persistent_context)\s*\(")


def is_ignored(path: str) -> bool:
    result = subprocess.run(
        ["git", "check-ignore", "--quiet", "--no-index", path],
        cwd=ROOT,
        check=False,
    )
    assert result.returncode in (0, 1), f"git check-ignore falló con {path}"
    return result.returncode == 0


@pytest.mark.parametrize("path", PERSONAL_PATHS)
def test_personal_files_are_ignored(path):
    assert is_ignored(path)


@pytest.mark.parametrize("path", SHARED_PATHS)
def test_templates_are_not_ignored(path):
    assert not is_ignored(path)


def test_tailored_directory_is_ignored():
    assert is_ignored("data/tailored/")
    assert is_ignored("data/tailored/2026-12-09-42.tex")
    assert is_ignored("data/tailored/2026-12-09-42.md")


def test_fake_templates_live_inside_tests():
    fixtures = ROOT / "tests" / "fixtures"
    names = ("master_cv.md", "cv_template.tex", "cover_letter_template.md")

    for name in names:
        assert (fixtures / name).is_file()
    assert "%%SUMMARY%%" in (fixtures / "cv_template.tex").read_text(encoding="utf-8")
    assert "%%FULL_NAME%%" in (fixtures / "cover_letter_template.md").read_text(encoding="utf-8")
    assert "<!-- id:" in (fixtures / "master_cv.md").read_text(encoding="utf-8")


def test_compose_ollama_service():
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    ollama = [
        service
        for service in services.values()
        if str(service.get("image", "")).startswith("ollama/ollama")
    ]
    assert len(ollama) == 1
    service = ollama[0]

    image, _, tag = service["image"].partition(":")
    assert image == "ollama/ollama"
    assert tag
    assert tag != "latest"

    ports = [str(port) for port in service["ports"]]
    assert ports == ["127.0.0.1:11434:11434"]

    assert "~/.ollama:/root/.ollama" in service["volumes"]


def read_env_example() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        assert sep, f"línea sin '=' en .env.example: {line}"
        values[key.strip()] = value.strip()
    return values


def test_env_example_keys():
    values = read_env_example()

    assert values.get("OLLAMA_BASE_URL")
    assert values["OLLAMA_MODEL"] == "qwen3.5:9b"
    assert values["CHROME_CDP_URL"] == "http://127.0.0.1:9222"
    assert values["DATABASE_URL"] == "postgresql://localhost/job_helper"


def test_readme_documents_default_model():
    model = read_env_example()["OLLAMA_MODEL"]
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")

    assert f"`{model}`" in readme
    assert "llama3.2" not in readme


ONE_HOME_RULE = (
    "A fact lives in one place; everything else links to it. "
    "Contracts (exit codes, fields, columns, errors) go in tables; "
    "context takes one or two sentences per section. "
    "A command or subcommand is explained once: the other interface is one line "
    "that names its notebook or its command."
)


def style_documentation_section() -> str:
    text = (REPO_ROOT / "docs" / "STYLE.md").read_text(encoding="utf-8")
    start = re.search(r"^## Documentation$", text, flags=re.MULTILINE)
    assert start is not None, "missing '## Documentation' in docs/STYLE.md"
    rest = text[start.end() :]
    end = re.search(r"^## ", rest, flags=re.MULTILINE)
    return rest if end is None else rest[: end.start()]


def test_style_docs_one_home_rule():
    assert ONE_HOME_RULE in style_documentation_section()


def test_no_playwright_browser_launch():
    sources = [
        path
        for folder in ("src", "scripts")
        if (ROOT / folder).is_dir()
        for path in (ROOT / folder).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    ]
    offenders = [
        str(path.relative_to(ROOT))
        for path in sources
        if PLAYWRIGHT_LAUNCH.search(path.read_text(encoding="utf-8", errors="ignore"))
    ]
    assert offenders == []


EXCLUSION_KEYS = {
    "title_keywords",
    "description_keywords",
    "technologies",
    "seniority",
    "companies",
    "sectors",
    "contract_types",
}

RUBRIC_WEIGHTS = {
    "stack": 40,
    "seniority": 20,
    "workplace_location": 20,
    "salary": 12,
    "company_size": 8,
}

PROFILE_SECTIONS = [
    "Resumen",
    "Experiencia (resumida)",
    "Stack principal",
    "Stack secundario",
    "Stack que no quiero",
    "Lo que busco",
    "Lo que no busco",
    "Idiomas",
    "Notas para el evaluador",
]


def assert_range(value, low, high):
    assert value == {"min": low, "max": high}
    assert value["min"] < value["max"]


def is_term_or_group(item) -> bool:
    if isinstance(item, str):
        return bool(item.strip())
    return (
        isinstance(item, list)
        and bool(item)
        and all(isinstance(term, str) and term.strip() for term in item)
    )


def test_criteria_template_structure():
    criteria = yaml.safe_load(
        (ROOT / "templates" / "criteria.example.yaml").read_text(encoding="utf-8")
    )
    assert set(criteria) >= {
        "searches",
        "exclusions",
        "languages",
        "rubric",
        "thresholds",
        "limits",
        "pacing",
    }

    assert isinstance(criteria["searches"], list)
    assert criteria["searches"]

    exclusions = criteria["exclusions"]
    assert set(exclusions) == EXCLUSION_KEYS
    for key in EXCLUSION_KEYS:
        assert isinstance(exclusions[key], list), key
        assert all(is_term_or_group(item) for item in exclusions[key]), key

    assert set(criteria["locations"]) >= {"europe", "poland"}

    assert criteria["languages"] == {"accepted": ["español", "inglés"]}

    weights = criteria["rubric"]["weights"]
    assert weights == RUBRIC_WEIGHTS
    assert sum(weights.values()) == 100

    assert criteria["thresholds"] == {"min_score": 65, "top_n": 5}
    assert criteria["limits"] == {
        "max_searches": 3,
        "max_cards_per_search": 25,
        "max_jobs_opened": 20,
    }

    pacing = criteria["pacing"]
    assert_range(pacing["typing_ms_per_char"], 90, 240)
    assert_range(pacing["between_actions_s"], 4, 12)
    assert pacing["long_pause"]["every_n_opens"] == 6
    assert_range(pacing["long_pause"]["seconds"], 30, 60)


def test_profile_template_sections():
    text = (ROOT / "templates" / "profile.example.md").read_text(encoding="utf-8")
    headings = [line[3:].strip() for line in text.splitlines() if line.startswith("## ")]
    assert headings == PROFILE_SECTIONS


def test_cli_entry_and_rich_dependency():
    manifest = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = manifest["project"]

    assert project["scripts"]["job-helper"] == "job_helper.cli:main"

    rich = [
        dependency
        for dependency in project["dependencies"]
        if re.match(r"rich\s*(>=|$|\[)", dependency)
    ]
    assert len(rich) == 1
    assert re.fullmatch(r"rich\s*>=\s*15\.0\.0(\s*,.*)?", rich[0])


FRONTEND_IGNORED_PATHS = [
    "frontend/node_modules/any-package/index.js",
    "frontend/.next/cache/x",
    "frontend/.env.local",
    "frontend/next-env.d.ts",
    "frontend/tsconfig.tsbuildinfo",
    "frontend/playwright-report/index.html",
    "frontend/test-results/report.json",
]

FRONTEND_SHARED_PATHS = [
    "frontend/.env.example",
    "frontend/package.json",
    "frontend/pnpm-lock.yaml",
    "frontend/pnpm-workspace.yaml",
]


@pytest.mark.parametrize("path", FRONTEND_IGNORED_PATHS)
def test_frontend_build_and_local_files_are_ignored(path):
    assert is_ignored(str(REPO_ROOT / path))


@pytest.mark.parametrize("path", FRONTEND_SHARED_PATHS)
def test_frontend_config_and_lock_file_are_not_ignored(path):
    assert not is_ignored(str(REPO_ROOT / path))
