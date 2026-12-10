from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from job_helper.application.forget_result import ForgetCount
from job_helper.infrastructure import tailored_files
from job_helper.infrastructure.tailored_files import FileTailoredDocuments
from job_helper.shared.errors import DataStoreError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
CV_TEXT = (FIXTURES / "cv_template.tex").read_text(encoding="utf-8")
LETTER_TEXT = (FIXTURES / "cover_letter_template.md").read_text(encoding="utf-8")

JOB_ID = "42"
GENERATED_ON = date(2026, 12, 9)
COMPANY = "Empresa Falsa"
PERSON = "Nombre Falso"
CV_NAME = "2026-12-09-42-CV-nombre-falso-empresa-falsa.tex"
LETTER_NAME = "2026-12-09-42-cover-letter-nombre-falso-empresa-falsa.md"
CUTOFF = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)


def documents(tmp_path):
    return FileTailoredDocuments(tmp_path / "tailored")


def write(
    docs, *, letter=None, force=False, generated_on=GENERATED_ON, cv=CV_TEXT, company=COMPANY
):
    return docs.write(
        job_id=JOB_ID,
        generated_on=generated_on,
        company=company,
        person=PERSON,
        cv=cv,
        letter=letter,
        force=force,
    )


def seed(directory, *names):
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        (directory / name).write_text("borrador\n", encoding="utf-8")


def test_write_names_file_with_generation_date(tmp_path):
    docs = documents(tmp_path)

    paths = write(docs)

    assert paths == (f"data/tailored/{CV_NAME}",)
    assert (tmp_path / "tailored" / CV_NAME).read_text(encoding="utf-8") == CV_TEXT
    assert not (tmp_path / "tailored" / LETTER_NAME).exists()


def test_write_names_cv_and_letter_with_the_same_generation_date(tmp_path):
    docs = documents(tmp_path)

    paths = write(docs, letter=LETTER_TEXT)

    assert paths == (f"data/tailored/{CV_NAME}", f"data/tailored/{LETTER_NAME}")
    assert (tmp_path / "tailored" / CV_NAME).read_text(encoding="utf-8") == CV_TEXT
    assert (tmp_path / "tailored" / LETTER_NAME).read_text(encoding="utf-8") == LETTER_TEXT


def test_write_letter_only_writes_no_cv(tmp_path):
    docs = documents(tmp_path)

    paths = write(docs, cv=None, letter=LETTER_TEXT)

    assert paths == (f"data/tailored/{LETTER_NAME}",)
    assert (tmp_path / "tailored" / LETTER_NAME).read_text(encoding="utf-8") == LETTER_TEXT
    assert not (tmp_path / "tailored" / CV_NAME).exists()


def test_write_uses_the_received_generation_date(tmp_path):
    docs = documents(tmp_path)

    paths = write(docs, generated_on=date(2025, 1, 2))

    name = "2025-01-02-42-CV-nombre-falso-empresa-falsa.tex"
    assert paths == (f"data/tailored/{name}",)
    assert (tmp_path / "tailored" / name).is_file()


def test_write_does_not_overwrite_without_force(tmp_path):
    docs = documents(tmp_path)
    directory = tmp_path / "tailored"
    seed(directory, CV_NAME, LETTER_NAME)
    (directory / CV_NAME).write_text("revisión manual", encoding="utf-8")

    paths = write(docs, letter=LETTER_TEXT)

    assert paths == (
        f"data/tailored/{CV_NAME} (conservado)",
        f"data/tailored/{LETTER_NAME} (conservado)",
    )
    assert (directory / CV_NAME).read_text(encoding="utf-8") == "revisión manual"


def test_write_overwrites_with_force(tmp_path):
    docs = documents(tmp_path)
    directory = tmp_path / "tailored"
    seed(directory, CV_NAME)
    (directory / CV_NAME).write_text("revisión manual", encoding="utf-8")

    paths = write(docs, force=True, cv="CV adaptado\n")

    assert paths == (f"data/tailored/{CV_NAME}",)
    assert (directory / CV_NAME).read_text(encoding="utf-8") == "CV adaptado\n"


def test_write_writes_only_existing_targets_with_force(tmp_path):
    docs = documents(tmp_path)
    directory = tmp_path / "tailored"
    seed(directory, CV_NAME)

    paths = write(docs, letter=LETTER_TEXT)

    assert paths == (
        f"data/tailored/{CV_NAME} (conservado)",
        f"data/tailored/{LETTER_NAME}",
    )
    assert (directory / CV_NAME).read_text(encoding="utf-8") == "borrador\n"
    assert (directory / LETTER_NAME).read_text(encoding="utf-8") == LETTER_TEXT


def test_write_failure_leaves_no_partial_file(tmp_path, monkeypatch):
    docs = documents(tmp_path)

    def refuse(*args, **kwargs):
        raise PermissionError("permiso denegado")

    monkeypatch.setattr(tailored_files.os, "replace", refuse)

    with pytest.raises(DataStoreError) as info:
        write(docs, letter=LETTER_TEXT)

    assert (info.value.kind, info.value.code) == ("UNAVAILABLE", "DATA_STORE_UNAVAILABLE")
    assert info.value.store == "tailored"
    assert isinstance(info.value.__cause__, PermissionError)
    assert sorted(path.name for path in (tmp_path / "tailored").iterdir()) == []


def test_forget_before_counts_only_older_generation_dates(tmp_path):
    directory = tmp_path / "tailored"
    seed(
        directory,
        "2026-10-31-1.tex",
        "2026-10-31-1.md",
        "2026-11-01-2.tex",
        "2026-12-09-3.md",
    )

    result = documents(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=2, unreadable=0)
    assert sorted(path.name for path in directory.iterdir()) == [
        "2026-11-01-2.tex",
        "2026-12-09-3.md",
    ]


def test_forget_before_dry_run_keeps_files(tmp_path):
    directory = tmp_path / "tailored"
    seed(directory, "2026-10-31-1.tex", "2026-10-30-2.md")
    docs = documents(tmp_path)

    dry = docs.forget_before(CUTOFF, dry_run=True)

    assert dry == ForgetCount(affected=2)
    assert len(list(directory.iterdir())) == 2
    assert docs.forget_before(CUTOFF, dry_run=False) == dry
    assert list(directory.iterdir()) == []


def test_forget_before_ignores_names_without_a_date(tmp_path):
    directory = tmp_path / "tailored"
    seed(
        directory,
        "2026-10-31-1.tex",
        "notas.md",
        "2026-13-40-2.tex",
        "2026-01-01-3.txt",
    )
    (directory / "2020-01-01-4.tex").mkdir()

    result = documents(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=1, unreadable=3)
    assert sorted(path.name for path in directory.iterdir()) == [
        "2020-01-01-4.tex",
        "2026-01-01-3.txt",
        "2026-13-40-2.tex",
        "notas.md",
    ]


def test_forget_before_missing_directory_is_zero(tmp_path):
    result = documents(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=0, unreadable=0)
    assert not (tmp_path / "tailored").exists()


def test_forget_before_wraps_oserror_in_data_store_error(tmp_path, monkeypatch):
    seed(tmp_path / "tailored", "2026-10-31-1.tex")

    def refuse(self, *args, **kwargs):
        raise PermissionError("permiso denegado")

    monkeypatch.setattr(Path, "unlink", refuse)

    with pytest.raises(DataStoreError) as info:
        documents(tmp_path).forget_before(CUTOFF, dry_run=False)

    assert (info.value.kind, info.value.code) == ("UNAVAILABLE", "DATA_STORE_UNAVAILABLE")
    assert info.value.store == "tailored"
    assert isinstance(info.value.__cause__, PermissionError)


def test_existing_lists_only_the_requested_files_that_exist(tmp_path):
    docs = documents(tmp_path)
    ask = {"job_id": JOB_ID, "generated_on": GENERATED_ON, "company": COMPANY, "person": PERSON}

    assert docs.existing(**ask, cv=True, letter=True) == ()

    write(docs)

    assert docs.existing(**ask, cv=True, letter=False) == (f"data/tailored/{CV_NAME} (conservado)",)
    assert docs.existing(**ask, cv=True, letter=True) == (f"data/tailored/{CV_NAME} (conservado)",)

    write(docs, letter=LETTER_TEXT, force=True)

    assert docs.existing(**ask, cv=True, letter=True) == (
        f"data/tailored/{CV_NAME} (conservado)",
        f"data/tailored/{LETTER_NAME} (conservado)",
    )


def test_existing_with_letter_only_checks_only_the_letter(tmp_path):
    docs = documents(tmp_path)
    directory = tmp_path / "tailored"
    seed(directory, CV_NAME, LETTER_NAME)
    ask = {"job_id": JOB_ID, "generated_on": GENERATED_ON, "company": COMPANY, "person": PERSON}

    assert docs.existing(**ask, cv=False, letter=True) == (
        f"data/tailored/{LETTER_NAME} (conservado)",
    )


def test_names_use_a_safe_company_and_person(tmp_path):
    docs = documents(tmp_path)

    paths = write(docs, letter=LETTER_TEXT, company="../Ñandú & Hijos, S.L. / Etc")

    assert paths == (
        "data/tailored/2026-12-09-42-CV-nombre-falso-nandu-hijos-s-l-etc.tex",
        "data/tailored/2026-12-09-42-cover-letter-nombre-falso-nandu-hijos-s-l-etc.md",
    )
    assert sorted(path.name for path in (tmp_path / "tailored").iterdir()) == sorted(
        path.rsplit("/", 1)[1] for path in paths
    )


def test_names_without_a_company_use_a_fixed_fallback(tmp_path):
    docs = documents(tmp_path)

    paths = write(docs, letter=LETTER_TEXT, company="")

    assert paths == (
        "data/tailored/2026-12-09-42-CV-nombre-falso-sin-empresa.tex",
        "data/tailored/2026-12-09-42-cover-letter-nombre-falso-sin-empresa.md",
    )
