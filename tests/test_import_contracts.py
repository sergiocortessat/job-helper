import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINT_IMPORTS = Path(sys.executable).parent / "lint-imports"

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
}


def importlinter_config() -> dict:
    with (ROOT / "pyproject.toml").open("rb") as file:
        return tomllib.load(file)["tool"]["importlinter"]


def contracts_by_type() -> dict[str, dict]:
    return {contract["type"]: contract for contract in importlinter_config()["contracts"]}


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


def test_two_contracts_configured():
    config = importlinter_config()
    assert config["root_package"] == "job_helper"
    assert config["include_external_packages"] is True
    assert len(config["contracts"]) == 2

    contracts = contracts_by_type()
    assert set(contracts) == {"layers", "forbidden"}

    layers = contracts["layers"]
    assert layers["containers"] == ["job_helper"]
    assert layers["layers"] == LAYERS
    assert layers["layers"][-1] == "(shared)"
    assert not any("bootstrap" in layer for layer in layers["layers"])

    forbidden = contracts["forbidden"]
    sources = {source.rsplit(".", 1)[-1] for source in forbidden["source_modules"]}
    assert sources == FORBIDDEN_SOURCES
    assert set(forbidden["forbidden_modules"]) == FORBIDDEN_LIBRARIES

    result = run_lint_imports(ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 kept, 0 broken" in result.stdout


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
    write_importlinter_toml(tmp_path / "pyproject.toml", importlinter_config())

    env = {**os.environ, "PYTHONPATH": str(tmp_path)}
    result = run_lint_imports(tmp_path, env)

    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert "0 kept, 2 broken" in output
    for contract in importlinter_config()["contracts"]:
        assert f"{contract['name']} BROKEN" in output
    assert "job_helper.shared.helpers -> job_helper.domain" in output
    assert "job_helper.domain.model -> job_helper.infrastructure" in output


def test_forbidden_contract_lists_libraries():
    forbidden = contracts_by_type()["forbidden"]
    assert {"mem0", "qdrant_client"} <= set(forbidden["forbidden_modules"])
    assert set(forbidden["forbidden_modules"]) == FORBIDDEN_LIBRARIES
