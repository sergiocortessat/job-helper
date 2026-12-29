from dataclasses import replace
from datetime import UTC, datetime

from job_helper.application.daily_result import (
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
    ShortlistEntry,
)
from job_helper.application.forget_result import ForgetCount, ForgetResult, StoreForget
from job_helper.application.messages import UNCITED_MARK
from job_helper.application.offer_results import (
    MarkResult,
    OfferSummary,
    RelatedOffer,
    ReopenResult,
    SimilarOffersResult,
)
from job_helper.presentation.shortlist_view import (
    checks_markdown,
    discards_markdown,
    error_markdown,
    forget_markdown,
    mark_markdown,
    offers_markdown,
    reopen_markdown,
    shortlist_markdown,
    similar_markdown,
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
    header = next(line for line in text.splitlines() if line.startswith("| ID"))
    cells = [cell.strip() for cell in header.strip("|").split("|")]
    assert len(cells) == 1 + 3 + 5 + 1
    assert cells[0] == "ID"
    assert cells[1] == "Puesto"
    assert "confianza" not in text.lower()


def test_shortlist_escapes_pipes_in_table_cells() -> None:
    top = (_entry(1, title="Dev | Senior", company="A|B"),)
    text = shortlist_markdown(_result(top=top))
    row = next(line for line in text.splitlines() if "Dev" in line and line.startswith("|"))
    assert "Dev \\| Senior" in row
    assert "A\\|B" in row
    header = next(line for line in text.splitlines() if line.startswith("| ID"))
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


def test_top_shows_job_id() -> None:
    text = shortlist_markdown(_result(top=(_entry(1), _entry(2))))
    rows = [line for line in text.splitlines() if line.startswith("| j")]
    assert len(rows) == 2
    assert rows[0].startswith("| j1 | 1. Python Dev |")
    assert rows[1].startswith("| j2 | 2. Python Dev |")


def _record(job_id: str = "123", **changes: object) -> OfferSummary:
    values: dict[str, object] = {
        "job_id": job_id,
        "state": "scored",
        "first_seen": RUN_AT,
        "score": 82.5,
        "title": "Python Dev",
        "company": "Acme",
    }
    values.update(changes)
    return OfferSummary(**values)  # type: ignore[arg-type]


def test_offers_markdown_empty() -> None:
    assert "No hay ofertas." in offers_markdown([])


def test_offers_markdown_table_columns_and_rows() -> None:
    discarded = _record("456", state="discarded", score=None, excluded_rule="title_term")
    text = offers_markdown([_record(), discarded])
    lines = text.splitlines()
    header = next(line for line in lines if line.startswith("| ID"))
    assert [c.strip() for c in header.strip("|").split("|")] == [
        "ID",
        "Título",
        "Empresa",
        "Estado",
        "Nota o regla",
        "Fecha",
        "URL",
    ]
    assert "| 123 | Python Dev | Acme | scored | 82.5 | 2026-12-02 09:30 |" in text
    assert "| 456 | Python Dev | Acme | discarded | title_term | 2026-12-02 09:30 |" in text


def test_offers_markdown_url_column_without_title_or_url() -> None:
    text = offers_markdown([_record("789", title=None, company=None, url=None)])
    assert text.rstrip().endswith("| https://www.linkedin.com/jobs/view/789/ |")
    assert "| 789 | — | — |" in text


def test_offers_markdown_url_column_keeps_title_and_stored_url() -> None:
    record = _record("321", url="https://www.linkedin.com/jobs/view/321/")
    text = offers_markdown([record])
    assert "| 321 | Python Dev | Acme |" in text
    assert text.rstrip().endswith("| https://www.linkedin.com/jobs/view/321/ |")


def test_offers_markdown_prefers_marked_at_and_escapes_pipes() -> None:
    marked = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
    record = _record(state="applied", marked_at=marked, title="Dev | Senior", score=None)
    text = offers_markdown([record])
    assert "Dev \\| Senior" in text
    assert "2026-12-05 18:00" in text
    assert "| applied | — |" in text


def test_mark_markdown_reports_state_and_date() -> None:
    marked = datetime(2026, 12, 5, 18, 0, tzinfo=UTC)
    text = mark_markdown(MarkResult(_record(state="applied", marked_at=marked), "updated"))
    assert text == "Oferta 123 (Python Dev) marcada como applied el 2026-12-05 18:00."


def test_mark_markdown_uses_url_without_title() -> None:
    text = mark_markdown(MarkResult(_record("55", state="rejected", title=None), "updated"))
    assert "https://www.linkedin.com/jobs/view/55/" in text
    assert "marcada como rejected" in text


def test_reopen_markdown_removed_and_missing() -> None:
    assert "reabierta" in reopen_markdown(ReopenResult("123", True, True))
    missing = reopen_markdown(ReopenResult("123", False, True))
    assert "123" in missing
    assert "no estaba" in missing


def test_motivos_show_similar_offer() -> None:
    similar = (
        RelatedOffer("9", "Backend previo", "Acme", "applied", 0.9),
        RelatedOffer("8", "Dev | Go", "Beta", "rejected", 0.8),
    )
    entry = replace(_entry(1), similar=similar)

    text = shortlist_markdown(_result(top=(entry,)))

    assert "- Parecida a: Backend previo (aplicada, 0,90)" in text
    assert "- Parecida a: Dev \\| Go (rechazada, 0,80)" in text
    assert text.index("motivo 1") < text.index("Parecida a")


def test_similar_line_shows_score_with_decimal_comma() -> None:
    similar = (
        RelatedOffer("1", "Uno", "Acme", "applied", 0.81),
        RelatedOffer("2", "Dos", "Acme", "rejected", 0.8),
        RelatedOffer("3", "Tres", "Acme", "applied", 0.8149),
    )
    entry = replace(_entry(1), similar=similar)

    text = shortlist_markdown(_result(top=(entry,)))

    assert "- Parecida a: Uno (aplicada, 0,81)" in text
    assert "- Parecida a: Dos (rechazada, 0,80)" in text
    assert "- Parecida a: Tres (aplicada, 0,81)" in text
    assert "0.81" not in text


def test_similarity_is_truncated_not_rounded() -> None:
    similar = (
        RelatedOffer("1", "Uno", "Acme", "applied", 0.798),
        RelatedOffer("2", "Dos", "Acme", "applied", 0.999),
    )
    entry = replace(_entry(1), similar=similar)
    result = SimilarOffersResult(
        "1",
        (
            RelatedOffer("2", "Dos", "Beta", "applied", 0.798),
            RelatedOffer("3", "Tres", "Gamma", "rejected", 0.999),
        ),
        0.7,
    )

    text = shortlist_markdown(_result(top=(entry,)))
    lines = similar_markdown(result).splitlines()

    assert "- Parecida a: Uno (aplicada, 0,79)" in text
    assert "- Parecida a: Dos (aplicada, 0,99)" in text
    assert lines[4].startswith("| 0,79 | 2 |")
    assert lines[5].startswith("| 0,99 | 3 |")


def test_motivos_without_similar_have_no_parecida_line() -> None:
    assert "Parecida a" not in shortlist_markdown(_result(top=(_entry(1),)))


def test_similar_markdown_table() -> None:
    result = SimilarOffersResult(
        "1",
        (
            RelatedOffer("2", "Dos", "Beta", "applied", 0.5),
            RelatedOffer("3", "Tres", "Gamma", "rejected", 0.25),
        ),
        0.7,
    )

    lines = similar_markdown(result).splitlines()

    assert lines[0] == "## Parecidas a 1"
    assert lines[2] == "| Parecido | ID | Título | Empresa | Estado | URL |"
    assert lines[4] == "| 0,50 | 2 | Dos | Beta | applied | https://www.linkedin.com/jobs/view/2/ |"
    assert lines[5] == (
        "| 0,25 | 3 | Tres | Gamma | rejected | https://www.linkedin.com/jobs/view/3/ |"
    )
    assert "Umbral de «Parecida a»: 0,7" in lines[-1]
    assert "." not in lines[-1].split(":")[1].split("(")[0]


def test_similar_markdown_missing_offer() -> None:
    text = similar_markdown(SimilarOffersResult("77", None, 0.7))

    assert "77" in text
    assert "no está en la memoria" in text
    assert "|" not in text


def test_similar_markdown_no_other_offers() -> None:
    text = similar_markdown(SimilarOffersResult("77", (), 0.7))

    assert "77" in text
    assert "No hay otras ofertas" in text
    assert "|" not in text


def test_similar_markdown_escapes_cells_and_dashes_empty_fields() -> None:
    result = SimilarOffersResult(
        "1",
        (
            RelatedOffer("2", "Dev | Sr", "Acme\nSL", "applied", 0.5),
            RelatedOffer("3", "", "", "rejected", 0.4),
        ),
        0.7,
    )

    lines = similar_markdown(result).splitlines()

    assert "Dev \\| Sr" in lines[4]
    assert "Acme SL" in lines[4]
    assert "| 0,40 | 3 | — | — | rejected |" in lines[5]


def test_uncited_note_marked() -> None:
    entry = replace(
        _entry(1),
        reasons={"stack": "motivo 1", "seniority": "motivo 2"},
        uncited=("stack",),
    )

    text = shortlist_markdown(_result(top=(entry,)))

    assert f"- stack: motivo 1 ({UNCITED_MARK})" in text
    assert f"- seniority: motivo 2 ({UNCITED_MARK})" not in text
    assert "- seniority: motivo 2" in text


FORGET_CUTOFF = datetime(2025, 12, 8, 9, 0, tzinfo=UTC)


def _forget_result(*, dry_run: bool = False, failed: bool = False) -> ForgetResult:
    runs: StoreForget
    if failed:
        runs = StoreForget("runs", None, "DATA_STORE_UNAVAILABLE", "OSError: disco lleno")
    else:
        runs = StoreForget("runs", ForgetCount(affected=4, unreadable=1))
    stores = (
        StoreForget("offers", ForgetCount(affected=3, unreadable=2)),
        StoreForget("memory", ForgetCount(affected=2)),
        StoreForget("shortlists", ForgetCount(affected=1)),
        runs,
        StoreForget("tailored", ForgetCount(affected=5)),
    )
    return ForgetResult(FORGET_CUTOFF, dry_run, stores)


def test_forget_markdown_dry_run_and_real_titles_differ() -> None:
    dry = forget_markdown(_forget_result(dry_run=True))
    real = forget_markdown(_forget_result())

    assert dry.startswith("## Simulación: se olvidaría lo anterior a 2025-12-08")
    assert "| Almacén | Se borrarían |" in dry
    assert real.startswith("## Olvidado lo anterior a 2025-12-08")
    assert "| Almacén | Borrados |" in real
    assert "Simulación" not in real
    assert dry != real


def test_forget_markdown_one_row_per_store_in_order() -> None:
    text = forget_markdown(_forget_result())

    # La primera fila es la cabecera y la segunda, el separador de la tabla.
    rows = [line for line in text.splitlines() if line.startswith("| ")][2:]
    assert len(rows) == 5
    assert rows[0].startswith("| Estado de ofertas |")
    assert rows[1].startswith("| Memoria semántica |")
    assert rows[2].startswith("| Shortlists |")
    assert rows[3].startswith("| Registro de ejecuciones |")
    assert rows[4].startswith("| Documentos adaptados |")
    assert "| 3 | 2 | correcto |" in rows[0]
    assert "| 4 | 1 | correcto |" in rows[3]


def test_forget_markdown_labels_the_tailored_store() -> None:
    text = forget_markdown(_forget_result())

    assert "| Documentos adaptados | 5 | 0 | correcto |" in text
    assert "tailored" not in text


def test_forget_markdown_labels_a_failed_tailored_store() -> None:
    failed = StoreForget("tailored", None, "DATA_STORE_UNAVAILABLE", "OSError: disco lleno")
    result = ForgetResult(FORGET_CUTOFF, False, (failed,))

    text = forget_markdown(result)

    assert "falló: DATA_STORE_UNAVAILABLE" in text
    assert "- Documentos adaptados: `DATA_STORE_UNAVAILABLE`" in text
    assert "tailored" not in text


def test_forget_markdown_lists_failed_store_with_its_code() -> None:
    text = forget_markdown(_forget_result(failed=True))

    assert "falló: DATA_STORE_UNAVAILABLE" in text
    assert "**Almacenes que fallaron:**" in text
    assert "- Registro de ejecuciones: `DATA_STORE_UNAVAILABLE`: OSError: disco lleno" in text
    assert "| 3 | 2 | correcto |" in text


def test_forget_markdown_without_failures_has_no_failure_list() -> None:
    assert "Almacenes que fallaron" not in forget_markdown(_forget_result())


def test_forget_markdown_has_no_offer_data() -> None:
    text = forget_markdown(_forget_result(failed=True))

    for personal in ("Python Dev", "Acme", "https://", "j1", "job_id"):
        assert personal not in text
