"""Tests de la vista en markdown del resultado de adaptar documentos."""

from datetime import date

from job_helper.application.tailor_result import TailorResult
from job_helper.presentation.tailor_view import tailor_markdown

GENERATED_ON = date(2026, 12, 9)
FILES = ("data/tailored/2026-12-09-42.tex", "data/tailored/2026-12-09-42.md")


def _result(**changes: object) -> TailorResult:
    values: dict[str, object] = {
        "files": FILES,
        "generated_on": GENERATED_ON,
        "tracing_disabled": True,
    }
    values.update(changes)
    return TailorResult(**values)  # type: ignore[arg-type]


def test_tailor_markdown_lists_written_files() -> None:
    text = tailor_markdown(_result())

    assert text.startswith("## Documentos adaptados del 2026-12-09")
    lines = text.splitlines()
    assert f"- {FILES[0]}" in lines
    assert f"- {FILES[1]}" in lines
    assert [line for line in lines if line.startswith("- ")].count(f"- {FILES[0]}") == 1


def test_tailor_markdown_shows_generation_date() -> None:
    text = tailor_markdown(_result(generated_on=date(2026, 1, 2)))

    assert "2026-01-02" in text.splitlines()[0]


def test_tailor_markdown_shows_tracing_notice() -> None:
    text = tailor_markdown(_result())

    assert "**Aviso:**" in text
    assert "LANGSMITH_TRACING=false" in text
    assert "no se envían trazas a LangSmith" in text


def test_tailor_markdown_without_tracing_notice_when_tracing_is_not_disabled() -> None:
    text = tailor_markdown(_result(tracing_disabled=False))

    assert "Aviso" not in text
    assert "LangSmith" not in text


def test_tailor_markdown_without_files_says_so() -> None:
    text = tailor_markdown(_result(files=()))

    assert "No se escribió ningún fichero." in text
    assert "- data/tailored/" not in text


def test_tailor_markdown_keeps_conserved_paths() -> None:
    conserved = tuple(f"{path} (conservado)" for path in FILES)

    text = tailor_markdown(_result(files=conserved))

    assert all(f"- {path}" in text.splitlines() for path in conserved)


def test_tailor_markdown_escapes_pipes_and_line_breaks_in_paths() -> None:
    path = "data/tailored/2026-12-09-42|x.tex"

    text = tailor_markdown(_result(files=(f"{path}\nsegunda línea",)))

    assert f"- {path.replace('|', '\\|')} segunda línea" in text
    assert "\nsegunda línea" not in text


def test_tailor_markdown_has_no_document_content() -> None:
    text = tailor_markdown(_result())

    for content in ("%%", "Nombre Falso", "Resumen adaptado", r"\role", "Education"):
        assert content not in text
