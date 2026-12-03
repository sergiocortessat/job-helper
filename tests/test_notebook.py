import ast
import json
from pathlib import Path

NOTEBOOK = Path(__file__).resolve().parent.parent / "notebooks" / "daily.ipynb"
MAX_CODE_LINES = 12
ALLOWED_PREFIXES = ("job_helper.bootstrap", "job_helper.presentation", "job_helper.shared.errors")
ALLOWED_OTHER = {"IPython.display"}


def _cells() -> list[dict]:
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))["cells"]


def _code_cells() -> list[dict]:
    return [cell for cell in _cells() if cell["cell_type"] == "code"]


def _source(cell: dict) -> str:
    source = cell["source"]
    return source if isinstance(source, str) else "".join(source)


def test_daily_notebook_cells() -> None:
    cells = _cells()
    assert [cell["cell_type"] for cell in cells] == ["markdown", "code", "code", "code"]


def test_daily_notebook_code_cells_are_thin() -> None:
    for cell in _code_cells():
        lines = [line for line in _source(cell).splitlines() if line.strip()]
        assert len(lines) <= MAX_CODE_LINES


def test_daily_notebook_has_no_outputs_or_execution_count() -> None:
    for cell in _code_cells():
        assert cell["outputs"] == []
        assert cell["execution_count"] is None


def test_daily_notebook_imports_only_bootstrap_and_presentation() -> None:
    modules: set[str] = set()
    for cell in _code_cells():
        for node in ast.walk(ast.parse(_source(cell))):
            if isinstance(node, ast.Import):
                modules.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module)
    assert modules
    for module in modules:
        assert module in ALLOWED_OTHER or module.startswith(ALLOWED_PREFIXES), module
        assert "infrastructure" not in module
        assert "domain" not in module
    assert any(module.startswith("job_helper.bootstrap") for module in modules)
    assert any(module.startswith("job_helper.presentation") for module in modules)


def test_result_guarded() -> None:
    run_cell = _source(_code_cells()[1])
    lines = [line.strip() for line in run_cell.splitlines()]
    assert "result = None" in lines
    assert "try:" in lines
    assert lines.index("result = None") < lines.index("try:")
    assert any(line.startswith("result = run_daily(") for line in lines)

    show_cell = _source(_code_cells()[2])
    first = show_cell.splitlines()[0].strip()
    assert first == "if result is not None:"
    assert "shortlist_markdown(result)" in show_cell
    assert "discards_markdown(result)" in show_cell
    assert "else:" in show_cell
