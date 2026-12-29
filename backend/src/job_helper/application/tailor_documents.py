"""Caso de uso: adaptar a una oferta guardada el CV y la carta, o solo la carta."""

from collections.abc import Iterable
from datetime import date

from job_helper.application.ports import (
    OfferStateStore,
    SemanticMemory,
    TailoredDocuments,
    TailorModel,
)
from job_helper.application.tailor_result import TailorResult
from job_helper.domain.documents.cv import render_cv
from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.letter import render_letter
from job_helper.domain.documents.master import MasterCv, is_known_id, parse_master
from job_helper.domain.documents.templates import LETTER_DATA_MARKERS
from job_helper.domain.models import OfferRecord
from job_helper.shared.errors import ErrorDetail, InvalidTailorResponseError, OfferTextNotFoundError


def tailor_documents(
    offers: OfferStateStore,
    memory: SemanticMemory,
    model: TailorModel,
    documents: TailoredDocuments,
    *,
    job_id: str,
    master_text: str,
    cv_template: str,
    letter_template: str | None,
    generated_on: date,
    letter: bool = False,
    letter_only: bool = False,
    force: bool = False,
) -> TailorResult:
    """Genera los documentos adaptados con el recorte guardado, el maestro y el modelo.

    El modelo solo da texto libre e ids; el caso de uso comprueba los ids y arma los
    documentos antes de escribirlos. Con `letter` genera el CV y la carta; con
    `letter_only`, solo la carta: se calcula el borrador igual que siempre, pero no
    se renderiza ni escribe el CV. Si `letter` y `letter_only` llegan juntos, manda
    `letter_only`. Todo lo que no necesita al modelo se comprueba antes de llamarlo:
    la plantilla de la carta, el texto de la oferta y los ficheros que ya existen
    (sin `force`).
    """
    wants_letter = letter or letter_only
    if wants_letter and letter_template is None:
        raise InvalidTailorResponseError(
            [ErrorDetail(field="letter_template", message="falta la plantilla de la carta")]
        )
    text = memory.load_text(job_id)
    if not text or not text.strip():
        raise OfferTextNotFoundError(job_id)
    master = _parse_master(master_text)
    record = offers.get(job_id)
    company = record.company if record is not None and record.company else ""
    if not force:
        kept = documents.existing(
            job_id=job_id,
            generated_on=generated_on,
            company=company,
            person=master.name,
            cv=not letter_only,
            letter=wants_letter,
        )
        if len(kept) == (2 if letter and not letter_only else 1):
            return TailorResult(kept, generated_on)
    draft = model.tailor_cv(text, master)
    _check_ids(draft.skills, master.section_ids, "skills")
    _check_ids(draft.ids, master.item_ids, "ids")
    cv = None if letter_only else _render_cv_document(cv_template, draft, master)
    letter_text: str | None = None
    if wants_letter and letter_template is not None:
        letter_draft = model.tailor_letter(text, master, draft)
        _check_ids(letter_draft.ids, frozenset((*draft.skills, *draft.ids)), "letter ids")
        data = _letter_data(master, record, generated_on)
        letter_text = _render_letter_document(letter_template, letter_draft, data)
    paths = documents.write(
        job_id=job_id,
        generated_on=generated_on,
        company=company,
        person=master.name,
        cv=cv,
        letter=letter_text,
        force=force,
    )
    return TailorResult(tuple(paths), generated_on)


def _parse_master(text: str) -> MasterCv:
    try:
        return parse_master(text)
    except ValueError as error:
        raise InvalidTailorResponseError(
            [ErrorDetail(field="master_cv", message=str(error))]
        ) from error


def _render_cv_document(template: str, draft: CvDraft, master: MasterCv) -> str:
    try:
        return render_cv(template, draft, master)
    except ValueError as error:
        raise InvalidTailorResponseError([ErrorDetail(field=None, message=str(error))]) from error


def _render_letter_document(template: str, draft: LetterDraft, data: dict[str, str]) -> str:
    try:
        return render_letter(template, draft, data)
    except ValueError as error:
        raise InvalidTailorResponseError([ErrorDetail(field=None, message=str(error))]) from error


def _check_ids(ids: Iterable[str], allowed: frozenset[str], label: str) -> None:
    """Todos los ids deben estar entre los `allowed`; si no, no se escribe nada."""
    unknown = tuple(name for name in dict.fromkeys(ids) if not is_known_id(name, allowed))
    if unknown:
        raise InvalidTailorResponseError(
            [ErrorDetail(field="ids", message=f"{len(unknown)} {label} no permitidos")]
        )


def _letter_data(
    master: MasterCv, record: OfferRecord | None, generated_on: date
) -> dict[str, str]:
    """Datos del maestro y de `OfferRecord`; los huecos sin dato quedan vacíos."""
    contact = master.contact
    company = record.company if record is not None and record.company else ""
    title = record.title if record is not None and record.title else ""
    values = {
        "FULL_NAME": master.name,
        "CONTACT": " · ".join(value for key in ("email", "phone") if (value := contact.get(key))),
        "LINKS": " · ".join(
            value for key in ("linkedin", "portfolio", "github") if (value := contact.get(key))
        ),
        "LOCATION": contact.get("location", ""),
        "DATE": generated_on.isoformat(),
        "COMPANY_NAME": company,
        "COMPANY_LOCATION": "",
        "JOB_TITLE": title,
    }
    return {name: values.get(name, "") for name in LETTER_DATA_MARKERS}
