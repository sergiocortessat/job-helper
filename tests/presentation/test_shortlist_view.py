from dataclasses import replace
from datetime import UTC, datetime

from job_helper.application import DailyResult
from job_helper.application.results import Discard, RunWarning, ScoreFailure, ShortlistEntry
from job_helper.presentation.shortlist_view import (
    checks_markdown,
    discards_markdown,
    error_markdown,
    shortlist_markdown,
)
from job_helper.shared.errors import ErrorDetail, InvalidScoreError, ScorerUnavailableError

RUN_AT = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)


def _entry(index: int, title: str = "Python Dev", company: str = "Acme") -> ShortlistEntry:
    return ShortlistEntry(
        job_id=f"j{index}",
        title=title,
        company=company,
        url=f"https://example.test/jobs/{index}",
        total=8.5 - index / 10,
        scores={
            "stack": 9.0,
            "seniority": 8.0,
            "workplace_location": 7.0,
            "salary": None,
            "company_size": 5.0,
        },
        reasons={"stack": f"motivo {index}", "salary": "sin dato"},
        position=1,
        search="python",
    )


def _result(**changes: object) -> DailyResult:
    values: dict[str, object] = {
        "run_at": RUN_AT,
        "min_score": 65.0,
        "top": (),
        "discards": (),
        "opened": 0,
        "already_seen": 0,
        "duplicates": 0,
        "limits_reached": (),
        "score_errors": (),
        "warnings": (),
        "unopened_by_limit": 0,
    }
    values.update(changes)
    return DailyResult(**values)  # type: ignore[arg-type]


def test_checks_without_problems_says_ready() -> None:
    assert checks_markdown([]) == "Todo está listo."


def test_checks_lists_each_problem() -> None:
    text = checks_markdown(["falta el perfil", "Ollama no responde"])
    assert "- falta el perfil" in text
    assert "- Ollama no responde" in text


def test_shortlist_with_empty_top_says_so_and_keeps_summary() -> None:
    text = shortlist_markdown(_result(opened=3, already_seen=2, duplicates=1))
    assert "No hay ofertas en el top." in text
    assert "Ofertas abiertas: 3" in text
    assert "Ya vistas (saltadas): 2" in text
    assert "Duplicados: 1" in text
    assert "Límites alcanzados: ninguno" in text
    assert "Fallos de puntuación: ninguno" in text


def test_shortlist_with_fewer_than_five_shows_only_those() -> None:
    top = tuple(_entry(index) for index in range(1, 4))
    text = shortlist_markdown(_result(top=top))
    assert "No hay ofertas en el top." not in text
    for index in range(1, 4):
        assert f"{index}. Python Dev" in text
        assert f"https://example.test/jobs/{index}" in text
        assert f"motivo {index}" in text
    assert "4. Python Dev" not in text
    assert "—" in text  # salario sin dato


def test_view_has_five_score_columns() -> None:
    text = shortlist_markdown(_result(top=(_entry(1),)))
    header = next(line for line in text.splitlines() if line.startswith("| Puesto"))
    cells = [cell.strip() for cell in header.strip("|").split("|")]
    assert len(cells) == 3 + 5 + 1
    assert "confianza" not in text.lower()


def test_shortlist_escapes_pipes_in_table_cells() -> None:
    top = (_entry(1, title="Dev | Senior", company="A|B"),)
    text = shortlist_markdown(_result(top=top))
    row = next(line for line in text.splitlines() if "Dev" in line and line.startswith("|"))
    assert "Dev \\| Senior" in row
    assert "A\\|B" in row
    header = next(line for line in text.splitlines() if line.startswith("| Puesto"))
    assert row.replace("\\|", "").count("|") == header.count("|")


def test_shortlist_reports_limits_and_score_failures() -> None:
    text = shortlist_markdown(
        _result(
            limits_reached=("max_jobs_opened",),
            score_errors=(ScoreFailure(job_id="j9", title="Roto", code="INVALID_SCORE"),),
        )
    )
    assert "max_jobs_opened" in text
    assert "Fallos de puntuación: 1" in text
    assert "Roto (j9): INVALID_SCORE" in text


def test_discards_empty() -> None:
    assert "No hay descartes." in discards_markdown(_result())


def test_discards_table_escapes_pipes() -> None:
    discards = (
        Discard(
            job_id="d1",
            title="Dev | PHP",
            company="X",
            phase="card",
            rule="title_term",
            matched="php|laravel",
        ),
    )
    text = discards_markdown(_result(discards=discards))
    assert "Dev \\| PHP (X)" in text
    assert "php\\|laravel" in text
    assert "card" in text
    assert "title_term" in text


def test_error_shows_code_message_and_details_without_traceback() -> None:
    error = ScorerUnavailableError("http://127.0.0.1:11434", "qwen3.5:9b", "sin conexión")
    text = error_markdown(error)
    assert "SCORER_UNAVAILABLE" in text
    assert "sin conexión" in text
    assert "base_url" in text
    assert "Traceback" not in text
    assert 'File "' not in text


def test_error_with_details_lists_fields() -> None:
    error = InvalidScoreError(
        "j1",
        [
            ErrorDetail(field="job_id", message="oferta j1"),
            ErrorDetail(field="stack", message="fuera de rango"),
        ],
    )
    text = error_markdown(error)
    assert "INVALID_SCORE" in text
    assert "- stack: fuera de rango" in text


def test_error_does_not_leak_secrets() -> None:
    error = ScorerUnavailableError("http://127.0.0.1:11434", "m", "fallo")
    text = error_markdown(error).lower()
    for word in ("api_key", "token", "password", "secret"):
        assert word not in text


def test_shortlist_markdown_warnings_block_only_with_warnings() -> None:
    assert "### Avisos" not in shortlist_markdown(_result(top=(_entry(1),)))
    warnings = (
        RunWarning("skipped_card", "python", ("title",)),
        RunWarning("skipped_job", "Roto (j7)", ("description",)),
        RunWarning("empty_search", "rust", ()),
    )
    for top in ((_entry(1),), ()):
        text = shortlist_markdown(_result(top=top, warnings=warnings))
        assert "### Avisos" in text
        assert "Tarjetas saltadas: 1. Ofertas saltadas: 1." in text
        assert "Tarjeta saltada: python (falta: title)" in text
        assert "Oferta saltada: Roto (j7) (falta: description)" in text
        assert "Empresa ilegible" not in text
        assert "Búsqueda sin tarjetas: rust" in text
        assert text.index("### Resumen") < text.index("### Avisos")


def test_summary_shows_unopened_and_positions() -> None:
    first = replace(_entry(1, title="Python Dev"), position=3, search="python | remoto")
    second = replace(_entry(2, title="Go Dev"), position=11, search="go")
    text = shortlist_markdown(_result(top=(first, second), unopened_by_limit=7))
    assert "- Candidatas sin abrir por el límite: 7" in text
    assert "### Posición en LinkedIn" in text
    assert "- 1. Python Dev: posición 3 en la búsqueda «python \\| remoto»" in text
    assert "- 2. Go Dev: posición 11 en la búsqueda «go»" in text
    assert text.index("### Resumen") < text.index("### Posición en LinkedIn")


def test_summary_without_top_shows_unopened_but_no_positions() -> None:
    text = shortlist_markdown(_result(unopened_by_limit=4))
    assert "- Candidatas sin abrir por el límite: 4" in text
    assert "### Posición en LinkedIn" not in text


def test_positions_come_before_warnings() -> None:
    warnings = (RunWarning("empty_search", "rust", ()),)
    text = shortlist_markdown(_result(top=(_entry(1),), warnings=warnings))
    assert text.index("### Posición en LinkedIn") < text.index("### Avisos")
