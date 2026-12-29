from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_helper.application.daily_result import (
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
    ShortlistEntry,
)
from job_helper.application.forget_result import ForgetCount
from job_helper.application.messages import UNCITED_MARK
from job_helper.application.offer_results import RelatedOffer
from job_helper.infrastructure.shortlist_files import MarkdownShortlistWriter
from job_helper.shared.errors import DataStoreError

CUTOFF = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)

SCORES = {
    "stack": 9.0,
    "seniority": 8.0,
    "workplace_location": 7.0,
    "salary": None,
    "company_size": 5.0,
}


def entry(job_id="1", total=77.25) -> ShortlistEntry:
    return ShortlistEntry(
        job_id=job_id,
        title=f"Backend Python {job_id}",
        company="Nubes Ficticias de Valencia S.L.",
        url=f"https://example.com/jobs/{job_id}",
        total=total,
        scores=SCORES,
        reasons={"stack": "encaja con FastAPI"},
        position=1,
        search="python",
    )


def result(run_at, top=(), **changes) -> DailyResult:
    values = dict(
        run_at=run_at,
        min_score=65,
        top=tuple(top),
        discards=(),
        opened=len(top),
        already_seen=0,
        duplicates=0,
        limits_reached=(),
        score_errors=(),
        warnings=(),
        unopened_by_limit=0,
    )
    values.update(changes)
    return DailyResult(**values)


def test_writes_day_file(tmp_path):
    directory = tmp_path / "shortlists"
    writer = MarkdownShortlistWriter(directory)

    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry()]))

    text = (directory / "2026-12-02.md").read_text(encoding="utf-8")
    assert text.startswith("# Shortlist 2026-12-02")
    assert "## 09:05" in text
    assert "Backend Python 1" in text
    assert "Nubes Ficticias de Valencia S.L." in text
    assert "Total: 77.2" in text or "Total: 77.3" in text
    assert f"\nID: {entry().job_id}\n" in text
    assert "sin dato" in text
    assert "encaja con FastAPI" in text
    assert "https://example.com/jobs/1" in text


def test_file_has_five_scores(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)

    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry()]))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "Confianza" not in text
    assert "company_trust" not in text
    for label in ("Stack", "Seniority", "Modalidad y ubicación", "Salario", "Tamaño de la empresa"):
        assert label in text


def test_second_run_appends(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)
    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry("1")]))
    first = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")

    writer.write(result(datetime(2026, 12, 2, 16, 40, tzinfo=UTC), [entry("2")]))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert text.startswith(first)
    assert text.count("# Shortlist 2026-12-02") == 1
    assert "## 16:40" in text
    assert "Backend Python 2" in text
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-12-02.md"]


def test_other_day_uses_other_file(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)
    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry()]))
    writer.write(result(datetime(2026, 12, 3, 9, 5, tzinfo=UTC), [entry()]))

    assert sorted(p.name for p in tmp_path.iterdir()) == ["2026-12-02.md", "2026-12-03.md"]


EMPTY_TOP_SENTENCE = "Ninguna oferta nueva llegó al umbral de 65 puntos."

WITH_DISCARDS = {
    "discards": (Discard("5", "Java Senior", "Acme", "card", "excluded_title", "java"),),
    "score_errors": (ScoreFailure("6", "Go Dev", "INVALID_SCORE"),),
    "opened": 2,
}


@pytest.mark.parametrize("changes", [WITH_DISCARDS, {}], ids=["con_descartes", "sin_candidatas"])
def test_empty_top(tmp_path, changes):
    writer = MarkdownShortlistWriter(tmp_path)

    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), **changes))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "## 09:05" in text
    assert EMPTY_TOP_SENTENCE in text
    assert "Sin ofertas en el top." not in text
    assert "###" not in text


def test_empty_top_shows_threshold_of_the_result(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)

    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), min_score=72.5))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "Ninguna oferta nueva llegó al umbral de 72.5 puntos." in text


def test_top_present_has_no_empty_sentence(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)

    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry()]))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "Ninguna oferta nueva" not in text


def test_writer_warnings_block_only_with_warnings(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)
    warnings = (
        RunWarning("skipped_card", "python", ("title",)),
        RunWarning("skipped_job", "Roto (j7)", ("description",)),
        RunWarning("empty_search", "rust", ()),
    )
    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry("1")]))
    writer.write(result(datetime(2026, 12, 2, 10, 5, tzinfo=UTC), [entry("2")], warnings=warnings))
    writer.write(result(datetime(2026, 12, 2, 11, 5, tzinfo=UTC), [], warnings=warnings))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    first, second, third = text.split("## 10:05")[0], *text.split("## 10:05")[1].split("## 11:05")
    assert "### Avisos" not in first
    for section in (second, third):
        assert "### Avisos" in section
        assert "- Tarjetas saltadas: 1. Ofertas saltadas: 1." in section
        assert "- Tarjeta saltada: python (falta: title)" in section
        assert "- Oferta saltada: Roto (j7) (falta: description)" in section
        assert "- Búsqueda sin tarjetas: rust" in section
    assert second.index("### Avisos") < second.index("Backend Python 2")
    assert third.index("### Avisos") < third.index("Ninguna oferta nueva")


def test_entry_lists_similar_offer(tmp_path):
    similar = (
        RelatedOffer("9", "Backend Python previo", "Acme", "applied", 0.91),
        RelatedOffer("8", "Dev Go", "Beta", "rejected", 0.75),
    )
    base = entry()
    with_similar = type(base)(**{**base.__dict__, "similar": similar})

    MarkdownShortlistWriter(tmp_path).write(
        result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [with_similar])
    )

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "- Parecida a: Backend Python previo (aplicada, 0,91)" in text
    assert "- Parecida a: Dev Go (rechazada, 0,75)" in text
    assert text.index("encaja con FastAPI") < text.index("Parecida a") < text.index("Enlace:")


def test_similar_line_shows_score_with_decimal_comma(tmp_path):
    similar = (
        RelatedOffer("1", "Uno", "Acme", "applied", 0.81),
        RelatedOffer("2", "Dos", "Acme", "rejected", 0.8),
        RelatedOffer("3", "Tres", "Acme", "applied", 0.8149),
    )
    base = entry()
    with_similar = type(base)(**{**base.__dict__, "similar": similar})

    MarkdownShortlistWriter(tmp_path).write(
        result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [with_similar])
    )

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "- Parecida a: Uno (aplicada, 0,81)" in text
    assert "- Parecida a: Dos (rechazada, 0,80)" in text
    assert "- Parecida a: Tres (aplicada, 0,81)" in text
    assert "0.81" not in text


def test_similar_line_truncates_score(tmp_path):
    similar = (
        RelatedOffer("1", "Uno", "Acme", "applied", 0.798),
        RelatedOffer("2", "Dos", "Acme", "rejected", 0.999),
        RelatedOffer("3", "Tres", "Acme", "applied", 0.80999999),
    )
    base = entry()
    with_similar = type(base)(**{**base.__dict__, "similar": similar})

    MarkdownShortlistWriter(tmp_path).write(
        result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [with_similar])
    )

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert "- Parecida a: Uno (aplicada, 0,79)" in text
    assert "- Parecida a: Dos (rechazada, 0,99)" in text
    assert "- Parecida a: Tres (aplicada, 0,80)" in text


def test_entry_without_similar_has_no_parecida_line(tmp_path):
    MarkdownShortlistWriter(tmp_path).write(
        result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [entry()])
    )

    assert "Parecida a" not in (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")


def test_uncited_note_marked(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path)
    marked = replace(
        entry(),
        reasons={"stack": "encaja con FastAPI", "seniority": "nivel medio"},
        uncited=("stack",),
    )

    writer.write(result(datetime(2026, 12, 2, 9, 5, tzinfo=UTC), [marked]))

    text = (tmp_path / "2026-12-02.md").read_text(encoding="utf-8")
    assert f"encaja con FastAPI ({UNCITED_MARK})" in text
    assert f"nivel medio ({UNCITED_MARK})" not in text
    assert text.count(UNCITED_MARK) == 1


def _shortlist(directory: Path, *names: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        (directory / name).write_text("# Shortlist\n", encoding="utf-8")


def test_forget_before_deletes_files_dated_before_the_cutoff_date(tmp_path):
    _shortlist(tmp_path, "2026-10-31.md", "2026-12-02.md")

    result = MarkdownShortlistWriter(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=1)
    assert not (tmp_path / "2026-10-31.md").exists()
    assert (tmp_path / "2026-12-02.md").exists()


def test_forget_before_keeps_the_file_of_the_cutoff_day(tmp_path):
    _shortlist(tmp_path, "2026-11-01.md")

    result = MarkdownShortlistWriter(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=0)
    assert (tmp_path / "2026-11-01.md").exists()


def test_forget_before_ignores_names_that_do_not_match(tmp_path):
    _shortlist(tmp_path, "2026-10-31.md", "notas.md", "2026-13-40.md", "2026-01-01.txt")
    (tmp_path / "2026-01-01.md").mkdir()

    result = MarkdownShortlistWriter(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=1)
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "2026-01-01.md",
        "2026-01-01.txt",
        "2026-13-40.md",
        "notas.md",
    ]


def test_forget_before_missing_directory_is_zero(tmp_path):
    writer = MarkdownShortlistWriter(tmp_path / "shortlists")

    assert writer.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=0)


def test_forget_before_dry_run_keeps_the_files(tmp_path):
    _shortlist(tmp_path, "2026-10-31.md", "2026-10-30.md")
    writer = MarkdownShortlistWriter(tmp_path)

    dry = writer.forget_before(CUTOFF, dry_run=True)

    assert dry == ForgetCount(affected=2)
    assert len(list(tmp_path.iterdir())) == 2
    assert writer.forget_before(CUTOFF, dry_run=False) == dry
    assert list(tmp_path.iterdir()) == []


def test_forget_before_wraps_oserror_in_data_store_error(tmp_path, monkeypatch):
    _shortlist(tmp_path, "2026-10-31.md")

    def refuse(self, *args, **kwargs):
        raise PermissionError("permiso denegado")

    monkeypatch.setattr(Path, "unlink", refuse)

    with pytest.raises(DataStoreError) as error:
        MarkdownShortlistWriter(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert error.value.code == "DATA_STORE_UNAVAILABLE"
    assert error.value.store == "shortlists"
    assert isinstance(error.value.__cause__, PermissionError)
