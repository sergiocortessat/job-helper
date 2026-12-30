import ast
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINT_IMPORTS = Path(sys.executable).parent / "lint-imports"
APPLICATION_DIR = ROOT / "src" / "job_helper" / "application"

LAYERS = ["(presentation) | (infrastructure)", "(application)", "(domain)", "(shared)"]
FORBIDDEN_SOURCES = {"domain", "application", "presentation", "shared"}
FORBIDDEN_LIBRARIES = {
    "playwright",
    "langchain",
    "langchain_core",
    "langchain_ollama",
    "langgraph",
    "mem0",
    "qdrant_client",
    "anthropic",
    "langchain_anthropic",
}


def importlinter_config() -> dict:
    with (ROOT / "pyproject.toml").open("rb") as file:
        return tomllib.load(file)["tool"]["importlinter"]


def layers_contract() -> dict:
    (contract,) = [c for c in importlinter_config()["contracts"] if c["type"] == "layers"]
    return contract


def libraries_contract() -> dict:
    (contract,) = [
        c
        for c in importlinter_config()["contracts"]
        if c["type"] == "forbidden" and "playwright" in c["forbidden_modules"]
    ]
    return contract


def presentation_contract() -> dict:
    (contract,) = [
        c
        for c in importlinter_config()["contracts"]
        if c["type"] == "forbidden" and c["forbidden_modules"] == ["job_helper.domain"]
    ]
    return contract


def contract_forbidding(library: str) -> dict:
    (contract,) = [
        c
        for c in importlinter_config()["contracts"]
        if c["type"] == "forbidden" and library in c["forbidden_modules"]
    ]
    return contract


def toml_value(value: object) -> str:
    # Las cadenas, booleanos y listas de cadenas de TOML coinciden con su forma JSON.
    return json.dumps(value)


def write_importlinter_toml(path: Path, config: dict) -> None:
    lines = ["[tool.importlinter]"]
    lines += [f"{key} = {toml_value(value)}" for key, value in config.items() if key != "contracts"]
    for contract in config["contracts"]:
        lines.append("")
        lines.append("[[tool.importlinter.contracts]]")
        lines += [f"{key} = {toml_value(value)}" for key, value in contract.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_lint_imports(cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [str(LINT_IMPORTS), "--no-cache", "--no-logo"],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def python_files() -> list[Path]:
    return sorted([*(ROOT / "src").rglob("*.py"), *(ROOT / "tests").rglob("*.py")])


def test_contracts_configured():
    config = importlinter_config()
    assert config["root_package"] == "job_helper"
    assert config["include_external_packages"] is True
    assert sorted(c["type"] for c in config["contracts"]) == ["forbidden"] * 4 + ["layers"]

    layers = layers_contract()
    assert layers["containers"] == ["job_helper"]
    assert layers["layers"] == LAYERS
    assert layers["layers"][-1] == "(shared)"
    assert not any("bootstrap" in layer for layer in layers["layers"])

    libraries = libraries_contract()
    sources = {source.rsplit(".", 1)[-1] for source in libraries["source_modules"]}
    assert sources == FORBIDDEN_SOURCES
    assert set(libraries["forbidden_modules"]) == FORBIDDEN_LIBRARIES

    presentation = presentation_contract()
    assert presentation["source_modules"] == ["*.presentation"]
    assert presentation["forbidden_modules"] == ["job_helper.domain"]
    assert presentation["allow_indirect_imports"] is True

    database = contract_forbidding("sqlalchemy")
    assert set(database["forbidden_modules"]) == {"sqlalchemy", "alembic", "psycopg"}
    assert "*.infrastructure" not in database["source_modules"]
    assert {"*.bootstrap", "*.main"} <= set(database["source_modules"])

    api = contract_forbidding("fastapi")
    assert set(api["forbidden_modules"]) == {
        "fastapi",
        "fastapi_offline",
        "starlette",
        "uvicorn",
    }
    assert {"*.presentation", "*.infrastructure"} <= set(api["source_modules"])
    assert not {"*.bootstrap", "*.main"} & set(api["source_modules"])

    result = run_lint_imports(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "5 kept, 0 broken" in result.stdout


def test_violations_break_contracts(tmp_path):
    package = tmp_path / "job_helper"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    for layer in ("shared", "domain", "application", "infrastructure", "presentation"):
        (package / layer).mkdir()
        (package / layer / "__init__.py").write_text("", encoding="utf-8")
    (package / "domain" / "model.py").write_text(
        "import job_helper.infrastructure\n", encoding="utf-8"
    )
    (package / "shared" / "helpers.py").write_text("import job_helper.domain\n", encoding="utf-8")
    (package / "application" / "service.py").write_text("import playwright\n", encoding="utf-8")
    (package / "presentation" / "view.py").write_text(
        "import job_helper.domain\nimport fastapi\n", encoding="utf-8"
    )
    (package / "presentation" / "api").mkdir()
    (package / "presentation" / "api" / "__init__.py").write_text("", encoding="utf-8")
    (package / "presentation" / "api" / "app.py").write_text("import fastapi\n", encoding="utf-8")
    (package / "bootstrap.py").write_text("import sqlalchemy\n", encoding="utf-8")
    write_importlinter_toml(tmp_path / "pyproject.toml", importlinter_config())

    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    result = run_lint_imports(tmp_path, env)

    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "0 kept, 5 broken" in output
    for contract in importlinter_config()["contracts"]:
        assert f"{contract['name']} BROKEN" in output
    assert "job_helper.shared.helpers -> job_helper.domain" in output
    assert "job_helper.domain.model -> job_helper.infrastructure" in output
    assert "job_helper.presentation.view -> job_helper.domain" in output
    assert "job_helper.presentation.view -> fastapi" in output
    assert "job_helper.presentation.api.app -> fastapi" not in output
    assert "job_helper.bootstrap -> sqlalchemy" in output


def test_forbidden_contract_lists_libraries():
    forbidden = libraries_contract()
    assert {"mem0", "qdrant_client"} <= set(forbidden["forbidden_modules"])
    assert set(forbidden["forbidden_modules"]) == FORBIDDEN_LIBRARIES


def test_application_package_has_no_reexports():
    tree = ast.parse((APPLICATION_DIR / "__init__.py").read_text(encoding="utf-8"))
    assert len(tree.body) == 1
    assert isinstance(tree.body[0], ast.Expr)
    assert isinstance(tree.body[0].value, ast.Constant)
    assert isinstance(tree.body[0].value.value, str)


def test_nobody_imports_names_from_application_package():
    submodules = {path.stem for path in APPLICATION_DIR.glob("*.py") if path.stem != "__init__"}
    submodules |= {path.name for path in APPLICATION_DIR.iterdir() if path.is_dir()}
    offenders = []
    for path in python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module != "job_helper.application":
                continue
            for alias in node.names:
                if alias.name not in submodules:
                    offenders.append(f"{path.relative_to(ROOT)}:{node.lineno} {alias.name}")
    assert offenders == []
