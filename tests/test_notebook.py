import ast
import json
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from types import ModuleType

import pytest

from job_helper.application.forget_result import ForgetCount, ForgetResult, StoreForget
from job_helper.application.offer_results import MarkResult, OfferSummary, ReopenResult
from job_helper.application.tailor_result import TailorResult

NOTEBOOK_DIR = Path(__file__).resolve().parent.parent / "notebooks"
NOTEBOOKS = sorted(NOTEBOOK_DIR.glob("*.ipynb"))
EXPECTED_NOTEBOOKS = {"daily", "mark", "list", "similar", "forget", "tailor"}
DAILY = NOTEBOOK_DIR / "daily.ipynb"
MAX_CODE_LINES = 12
ALLOWED_PREFIXES = ("job_helper.bootstrap", "job_helper.presentation", "job_helper.shared.errors")
ALLOWED_OTHER = {"IPython.display"}
RUN_AT = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)


def _cells(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["cells"]


def _code_cells(path: Path) -> list[dict]:
    return [cell for cell in _cells(path) if cell["cell_type"] == "code"]


def _source(cell: dict) -> str:
    source = cell["source"]
    return source if isinstance(source, str) else "".join(source)


def test_all_notebooks_present() -> None:
    assert {path.stem for path in NOTEBOOKS} == EXPECTED_NOTEBOOKS
    assert all(path.suffix == ".ipynb" for path in NOTEBOOKS)


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.name)
def test_notebook_cells(path: Path) -> None:
    cells = _cells(path)
    assert [cell["cell_type"] for cell in cells] == ["markdown", "code", "code", "code"]


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.name)
def test_notebook_code_cells_are_thin(path: Path) -> None:
    for cell in _code_cells(path):
        lines = [line for line in _source(cell).splitlines() if line.strip()]
        assert len(lines) <= MAX_CODE_LINES


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.name)
def test_notebook_has_no_outputs_or_execution_count(path: Path) -> None:
    for cell in _code_cells(path):
        assert cell["outputs"] == []
        assert cell["execution_count"] is None


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.name)
def test_notebook_imports_only_allowed_modules(path: Path) -> None:
    modules: set[str] = set()
    for cell in _code_cells(path):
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
    run_cell = _source(_code_cells(DAILY)[1])
    lines = [line.strip() for line in run_cell.splitlines()]
    assert "result = None" in lines
    assert "try:" in lines
    assert lines.index("result = None") < lines.index("try:")
    assert any(line.startswith("result = run_daily(") for line in lines)

    show_cell = _source(_code_cells(DAILY)[2])
    first = show_cell.splitlines()[0].strip()
    assert first == "if result is not None:"
    assert "shortlist_markdown(result)" in show_cell
    assert "discards_markdown(result)" in show_cell
    assert "else:" in show_cell


class _Shown:
    """Registro de lo que el notebook muestra con `display`."""

    def __init__(self) -> None:
        self.texts: list[str] = []


def _fake_display(shown: _Shown) -> ModuleType:
    module = ModuleType("IPython.display")

    class Markdown:
        def __init__(self, data: str) -> None:
            self.data = data

    def display(obj: object) -> None:
        shown.texts.append(obj.data)

    module.Markdown = Markdown
    module.display = display
    return module


def _fake_bootstrap(root: Path, calls: list[tuple]) -> ModuleType:
    module = ModuleType("job_helper.bootstrap")

    def mark_offer(root_arg: Path, action: str, job_id: str, at: object = None) -> MarkResult:
        calls.append(("mark_offer", root_arg, action, job_id))
        summary = OfferSummary(job_id=job_id, state=action, first_seen=RUN_AT, marked_at=RUN_AT)
        return MarkResult(record=summary, memory="updated")

    def reopen_offer(root_arg: Path, job_id: str) -> ReopenResult:
        calls.append(("reopen_offer", root_arg, job_id))
        return ReopenResult(job_id=job_id, removed=True, memory_ok=True)

    def forget_old_data(
        root_arg: Path, *, dry_run: bool = False, now: object = None
    ) -> ForgetResult:
        calls.append(("forget_old_data", root_arg, dry_run))
        stores = (StoreForget(store="offers", count=ForgetCount(affected=3)),)
        return ForgetResult(cutoff=RUN_AT, dry_run=dry_run, stores=stores)

    def list_offers(root_arg: Path, state: str | None = None) -> list[OfferSummary]:
        calls.append(("list_offers", root_arg, state))
        return []

    def run_tailor(
        root_arg: Path,
        job_id: str,
        *,
        letter: bool = False,
        letter_only: bool = False,
        force: bool = False,
    ) -> TailorResult:
        calls.append(("run_tailor", root_arg, job_id, letter, letter_only, force))
        return TailorResult(
            files=("data/tailored/2026-12-09-42.md",),
            generated_on=date(2026, 12, 9),
            tracing_disabled=True,
        )

    module.find_project_root = lambda: root
    module.mark_offer = mark_offer
    module.reopen_offer = reopen_offer
    module.forget_old_data = forget_old_data
    module.list_offers = list_offers
    module.run_tailor = run_tailor
    return module


def _run_mark(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, ref: str, action: str
) -> tuple[dict, list[tuple], _Shown]:
    """Ejecuta las tres celdas de `mark.ipynb` con `bootstrap` y `IPython.display` dobles.

    Entre la celda de variables y la de ejecución cambia `ref` y `action`, como lo haría la
    persona antes de ejecutar.
    """
    calls: list[tuple] = []
    shown = _Shown()
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", _fake_bootstrap(tmp_path, calls))
    monkeypatch.setitem(sys.modules, "IPython.display", _fake_display(shown))
    cells = _code_cells(NOTEBOOK_DIR / "mark.ipynb")
    namespace: dict = {}
    exec(compile(_source(cells[0]), "mark.ipynb[1]", "exec"), namespace)
    namespace["ref"] = ref
    namespace["action"] = action
    exec(compile(_source(cells[1]), "mark.ipynb[2]", "exec"), namespace)
    exec(compile(_source(cells[2]), "mark.ipynb[3]", "exec"), namespace)
    return namespace, calls, shown


@pytest.mark.parametrize("action", ["applied", "rejected"])
def test_mark_valid_action_calls_mark_offer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, action: str
) -> None:
    namespace, calls, shown = _run_mark(monkeypatch, tmp_path, "4321", action)

    assert calls == [("mark_offer", tmp_path, action, "4321")]
    assert namespace["result"] is not None
    assert "4321" in shown.texts[-1]


def test_mark_reopen_calls_reopen_offer(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    namespace, calls, shown = _run_mark(monkeypatch, tmp_path, "4321", "reopen")

    assert calls == [("reopen_offer", tmp_path, "4321")]
    assert namespace["result"] is not None
    assert "4321" in shown.texts[-1]


@pytest.mark.parametrize("action", ["archived", "", "APPLIED"])
def test_mark_invalid_action_does_not_call_bootstrap(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, action: str
) -> None:
    namespace, calls, shown = _run_mark(monkeypatch, tmp_path, "4321", action)

    assert calls == []
    assert namespace["result"] is None
    assert any("applied" in text and "rejected" in text for text in shown.texts)
    assert "no produjo resultado" in shown.texts[-1]


def _run_forget(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, confirmar: bool | None = None
) -> tuple[list[tuple], _Shown]:
    """Ejecuta las tres celdas de código de `forget.ipynb` con `bootstrap` doble.

    Sin `confirmar` se usa el valor que trae el notebook. Con un valor, se sustituye después
    de la celda de variables, como lo haría la persona antes de la celda de borrado.
    """
    calls: list[tuple] = []
    shown = _Shown()
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", _fake_bootstrap(tmp_path, calls))
    monkeypatch.setitem(sys.modules, "IPython.display", _fake_display(shown))
    cells = _code_cells(NOTEBOOK_DIR / "forget.ipynb")
    namespace: dict = {}
    exec(compile(_source(cells[0]), "forget.ipynb[1]", "exec"), namespace)
    if confirmar is not None:
        namespace["confirmar"] = confirmar
    exec(compile(_source(cells[1]), "forget.ipynb[2]", "exec"), namespace)
    exec(compile(_source(cells[2]), "forget.ipynb[3]", "exec"), namespace)
    return calls, shown


def test_forget_dry_run_cell_only_counts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    cells = _code_cells(NOTEBOOK_DIR / "forget.ipynb")
    calls: list[tuple] = []
    shown = _Shown()
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", _fake_bootstrap(tmp_path, calls))
    monkeypatch.setitem(sys.modules, "IPython.display", _fake_display(shown))
    namespace: dict = {}
    exec(compile(_source(cells[0]), "forget.ipynb[1]", "exec"), namespace)
    exec(compile(_source(cells[1]), "forget.ipynb[2]", "exec"), namespace)

    assert calls == [("forget_old_data", tmp_path, True)]
    assert "Simulación" in shown.texts[-1]
    assert "Borrados" not in shown.texts[-1]


def test_forget_without_confirmation_does_not_delete(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls, shown = _run_forget(monkeypatch, tmp_path)

    assert calls == [("forget_old_data", tmp_path, True)]
    assert "No se ha borrado nada" in shown.texts[-1]


def test_forget_with_confirmation_deletes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls, shown = _run_forget(monkeypatch, tmp_path, confirmar=True)

    assert calls == [("forget_old_data", tmp_path, True), ("forget_old_data", tmp_path, False)]
    assert "Olvidado" in shown.texts[-1]
    assert "No se ha borrado nada" not in shown.texts[-1]


def _run_tailor(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, *, edits: dict[str, str] | None = None
) -> tuple[list[tuple], _Shown]:
    """Ejecuta las celdas de `tailor.ipynb` con `bootstrap` y `IPython.display` dobles.

    La celda de parámetros también llama a `run_tailor`, así que `edits` cambia el texto
    de esa celda igual que lo haría la persona antes de ejecutarla.
    """
    calls: list[tuple] = []
    shown = _Shown()
    monkeypatch.setitem(sys.modules, "job_helper.bootstrap", _fake_bootstrap(tmp_path, calls))
    monkeypatch.setitem(sys.modules, "IPython.display", _fake_display(shown))
    cells = _code_cells(NOTEBOOK_DIR / "tailor.ipynb")
    namespace: dict = {}
    exec(compile(_source(cells[0]), "tailor.ipynb[1]", "exec"), namespace)
    source = _source(cells[1])
    for old, new in (edits or {}).items():
        assert old in source
        source = source.replace(old, new)
    exec(compile(source, "tailor.ipynb[2]", "exec"), namespace)
    exec(compile(_source(cells[2]), "tailor.ipynb[3]", "exec"), namespace)
    return calls, shown


def test_tailor_notebook_passes_letter_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls, shown = _run_tailor(monkeypatch, tmp_path, edits={'ref = ""': 'ref = "42"'})

    assert calls == [
        ("list_offers", tmp_path, None),
        ("run_tailor", tmp_path, "42", False, False, False),
    ]
    assert "data/tailored/2026-12-09-42.md" in shown.texts[-1]

    calls, shown = _run_tailor(
        monkeypatch,
        tmp_path,
        edits={'ref = ""': 'ref = "42"', "letter_only = False": "letter_only = True"},
    )

    assert calls == [
        ("list_offers", tmp_path, None),
        ("run_tailor", tmp_path, "42", False, True, False),
    ]
    assert "data/tailored/2026-12-09-42.md" in shown.texts[-1]
