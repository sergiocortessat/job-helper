from datetime import date, datetime
from pathlib import Path

import pytest

from job_helper.application.forget_result import ForgetCount
from job_helper.application.tailor_documents import tailor_documents
from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.templates import CV_MARKERS
from job_helper.domain.models import OfferRecord
from job_helper.shared.errors import (
    InvalidTailorResponseError,
    OfferTextNotFoundError,
    SemanticMemoryError,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
MASTER = (FIXTURES / "master_cv.md").read_text(encoding="utf-8")
CV_TEMPLATE = (FIXTURES / "cv_template.tex").read_text(encoding="utf-8")
LETTER_TEMPLATE = (FIXTURES / "cover_letter_template.md").read_text(encoding="utf-8")

JOB_ID = "42"
OFFER_TEXT = "Puesto Beta en Empresa Falsa. Descripción de la oferta."
GENERATED_ON = date(2026, 12, 9)
SKILLS = ("skill-backend",)
IDS = ("proj-alpha", "role-beta")
CV_PATH = "data/tailored/2026-12-09-42.tex"
LETTER_PATH = "data/tailored/2026-12-09-42.md"
_DEFAULT = object()


def _record(*, title="Puesto Beta", company="Empresa Falsa"):
    return OfferRecord(
        job_id=JOB_ID,
        state="scored",
        first_seen=datetime(2026, 12, 1, 9, 0),
        title=title,
        company=company,
    )


class FakeOfferStore:
    """Almacén falso: devuelve una `OfferRecord` y anota las lecturas."""

    def __init__(self, record):
        self.record = record
        self.calls = []

    def get(self, job_id):
        self.calls.append(job_id)
        return self.record


class FakeMemory:
    """Memoria falsa: devuelve el recorte guardado o falla con un error del catálogo."""

    def __init__(self, text, error=None):
        self.text = text
        self.error = error
        self.calls = []

    def load_text(self, job_id):
        self.calls.append(job_id)
        if self.error is not None:
            raise self.error
        return self.text


class FakeModel:
    """Modelo falso: devuelve borradores válidos y anota sus llamadas."""

    def __init__(self, cv=None, letter=None):
        self.cv = cv or CvDraft("Resumen adaptado", SKILLS, IDS, "análisis de la oferta")
        self.letter = letter or LetterDraft(("Apertura", "Relevancia", "Motivación"), IDS)
        self.calls = []

    def tailor_cv(self, offer_text, master):
        self.calls.append(("cv", offer_text, master))
        return self.cv

    def tailor_letter(self, offer_text, master, draft):
        self.calls.append(("letter", offer_text, master, draft))
        return self.letter


class FakeDocuments:
    """Almacén falso: anota las escrituras y nombra los ficheros conservados."""

    def __init__(self, *, conserved=False, error=None):
        self.conserved = conserved
        self.error = error
        self.writes = []

    def write(self, *, job_id, generated_on, company, person, cv, letter, force):
        self.writes.append(
            {
                "job_id": job_id,
                "generated_on": generated_on,
                "company": company,
                "person": person,
                "cv": cv,
                "letter": letter,
                "force": force,
            }
        )
        if self.error is not None:
            raise self.error
        names = [f"data/tailored/{generated_on.isoformat()}-{job_id}.tex"]
        if letter is not None:
            names.append(f"data/tailored/{generated_on.isoformat()}-{job_id}.md")
        if self.conserved and not force:
            return tuple(f"{name} (conservado)" for name in names)
        return tuple(names)

    def existing(self, *, job_id, generated_on, company, person, letter):
        if not self.conserved:
            return ()
        names = [f"data/tailored/{generated_on.isoformat()}-{job_id}.tex"]
        if letter:
            names.append(f"data/tailored/{generated_on.isoformat()}-{job_id}.md")
        return tuple(f"{name} (conservado)" for name in names)

    def forget_before(self, cutoff, *, dry_run):
        return ForgetCount(0)


class Fakes:
    """Los cuatro dobles en memoria y los datos por nombre del caso de uso."""

    def __init__(
        self,
        *,
        text=OFFER_TEXT,
        memory_error=None,
        record=_DEFAULT,
        cv=None,
        letter=None,
        conserved=False,
        write_error=None,
    ):
        self.offers = FakeOfferStore(_record() if record is _DEFAULT else record)
        self.memory = FakeMemory(text, memory_error)
        self.model = FakeModel(cv, letter)
        self.documents = FakeDocuments(conserved=conserved, error=write_error)
        self.data = {
            "job_id": JOB_ID,
            "master_text": MASTER,
            "cv_template": CV_TEMPLATE,
            "letter_template": LETTER_TEMPLATE,
            "generated_on": GENERATED_ON,
        }

    def run(self, **kwargs):
        return tailor_documents(
            self.offers, self.memory, self.model, self.documents, **(self.data | kwargs)
        )


def test_tailor_writes_cv_with_all_four_blocks():
    fakes = Fakes()

    result = fakes.run()

    assert result.files == (CV_PATH,)
    assert result.generated_on == GENERATED_ON
    assert fakes.memory.calls == [JOB_ID]
    assert fakes.offers.calls == [JOB_ID]
    write = fakes.documents.writes[0]
    assert write["force"] is False
    assert write["generated_on"] == GENERATED_ON
    assert write["company"] == "Empresa Falsa"
    assert write["person"] == "Nombre Falso"
    assert write["letter"] is None
    cv = write["cv"]
    assert all(f"%%{name}%%" not in cv for name in CV_MARKERS)
    assert "Resumen adaptado" in cv
    assert r"\textbf{Backend:}" in cv
    assert "Proyecto Alfa" in cv
    assert r"\role" in cv
    assert r"\documentclass{article}" in cv
    assert "Education" in cv


def test_tailor_with_letter_writes_markdown_from_master_and_offer_record():
    fakes = Fakes()

    result = fakes.run(letter=True)

    assert result.files == (CV_PATH, LETTER_PATH)
    write = fakes.documents.writes[0]
    letter = write["letter"]
    assert letter is not None
    assert "%%" not in letter
    assert "Nombre Falso" in letter
    assert "persona@example.com" in letter
    assert "Empresa Falsa" in letter
    assert "Puesto Beta" in letter
    assert GENERATED_ON.isoformat() in letter
    assert "Apertura" in letter
    assert "Atentamente," in letter
    assert [name for name, *_ in fakes.model.calls] == ["cv", "letter"]


def test_tailor_reports_conserved_files_without_force():
    fakes = Fakes(conserved=True)

    conserved = fakes.run()
    calls_before_force = list(fakes.model.calls)
    rewritten = fakes.run(force=True)

    assert conserved.files == (f"{CV_PATH} (conservado)",)
    assert calls_before_force == []
    assert len(fakes.documents.writes) == 1
    assert fakes.documents.writes[0]["force"] is True
    assert all("conservado" not in path for path in rewritten.files)


def test_tailor_skips_the_model_only_when_every_requested_file_exists():
    fakes = Fakes(conserved=True)

    result = fakes.run(letter=True)

    assert result.files == (f"{CV_PATH} (conservado)", f"{LETTER_PATH} (conservado)")
    assert fakes.model.calls == []
    assert fakes.documents.writes == []


@pytest.mark.parametrize("text", [None, "", "   "])
def test_tailor_missing_text_raises_offer_text_not_found(text):
    fakes = Fakes(text=text)

    with pytest.raises(OfferTextNotFoundError) as info:
        fakes.run(letter=True)

    assert (info.value.kind, info.value.code) == ("NOT_FOUND", "OFFER_TEXT_NOT_FOUND")
    assert info.value.job_id == JOB_ID


def test_tailor_missing_text_skips_model_and_writes():
    fakes = Fakes(text=None)

    with pytest.raises(OfferTextNotFoundError):
        fakes.run(letter=True)

    assert fakes.model.calls == []
    assert fakes.documents.writes == []


def test_tailor_memory_failure_propagates_semantic_memory_error():
    cause = OSError("qdrant bloqueado")
    error = SemanticMemoryError("qdrant bloqueado")
    error.__cause__ = cause
    fakes = Fakes(memory_error=error)

    with pytest.raises(SemanticMemoryError) as info:
        fakes.run()

    assert info.value is error
    assert info.value.__cause__ is cause
    assert fakes.model.calls == []
    assert fakes.documents.writes == []


def test_tailor_calls_model_once_per_document_with_shared_selection():
    fakes = Fakes()

    fakes.run(letter=True)

    assert [name for name, *_ in fakes.model.calls] == ["cv", "letter"]
    cv_call, letter_call = fakes.model.calls
    assert cv_call[1] == OFFER_TEXT == letter_call[1]
    assert letter_call[2] is cv_call[2]
    assert letter_call[3] is fakes.model.cv
    assert letter_call[3].ids == fakes.model.cv.ids
    assert letter_call[3].analysis == fakes.model.cv.analysis


def test_tailor_without_letter_calls_model_once():
    fakes = Fakes()

    fakes.run()

    assert [name for name, *_ in fakes.model.calls] == ["cv"]


@pytest.mark.parametrize("field", ["skills", "ids"])
def test_tailor_rejects_unknown_ids(field):
    draft = CvDraft(
        "Resumen",
        ("no-existe",) if field == "skills" else SKILLS,
        IDS if field == "skills" else (*IDS, "no-existe"),
    )
    fakes = Fakes(cv=draft)

    with pytest.raises(InvalidTailorResponseError) as info:
        fakes.run(letter=True)

    assert info.value.code == "INVALID_TAILOR_RESPONSE"
    assert any(detail.field == "ids" for detail in info.value.details)
    assert [name for name, *_ in fakes.model.calls] == ["cv"]
    assert fakes.documents.writes == []


def test_tailor_rejects_unknown_ids_in_letter():
    fakes = Fakes(letter=LetterDraft(("Apertura", "Relevancia", "Motivación"), ("no-existe",)))

    with pytest.raises(InvalidTailorResponseError):
        fakes.run(letter=True)

    assert fakes.documents.writes == []


@pytest.mark.parametrize("record", [None, _record(title=None, company=None)])
def test_tailor_offer_record_without_title_or_company_invents_nothing(record):
    fakes = Fakes(record=record)

    fakes.run(letter=True)

    letter = fakes.documents.writes[0]["letter"]
    assert "%%" not in letter
    assert "Nombre Falso" in letter
    assert "A la atención de \n" in letter
    assert "Puesto: \n" in letter
    assert "Apertura" in letter
    assert "Puesto: Apertura" not in letter


def test_tailor_rejects_unknown_template_marker_as_invalid_tailor_response():
    fakes = Fakes()

    with pytest.raises(InvalidTailorResponseError) as info:
        fakes.run(cv_template="%%SUMMARY%%\n%%DESCONOCIDO%%\n")

    assert info.value.code == "INVALID_TAILOR_RESPONSE"
    assert isinstance(info.value.__cause__, ValueError)
    assert fakes.documents.writes == []


def test_tailor_with_letter_requires_a_letter_template():
    fakes = Fakes()

    with pytest.raises(InvalidTailorResponseError):
        fakes.run(letter=True, letter_template=None)

    assert fakes.model.calls == []
    assert fakes.documents.writes == []
