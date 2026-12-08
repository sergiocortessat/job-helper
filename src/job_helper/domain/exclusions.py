"""Reglas que descartan una oferta antes de puntuarla."""

from collections.abc import Iterable

from job_helper.domain.criteria import Criteria, TermGroup
from job_helper.domain.languages import (
    EXTRA_MARKS,
    LANGUAGES,
    REQUIREMENT_MARKS,
    accepted_languages,
)
from job_helper.domain.models import Exclusion, JobPosting
from job_helper.shared.text import contains_term, split_sentences


def find_exclusion(posting: JobPosting, criteria: Criteria) -> Exclusion | None:
    """Devuelve la primera regla que descarta la oferta, o `None` si ninguna lo hace.

    Las reglas van en este orden: empresa, título, contrato, seniority, sector,
    mínimo de empleados, tecnologías, palabras de la descripción e idioma no aceptado.
    Una regla cuyo campo vale `None` (fase tarjeta) se salta; la de tecnologías busca
    entonces solo en el título.
    """
    exclusions = criteria.exclusions
    excluded = _first_term_exclusion(
        (
            ("companies", (posting.company,), exclusions.companies),
            ("title_keywords", (posting.title,), exclusions.title_keywords),
            ("contract_types", (posting.contract_type,), exclusions.contract_types),
            ("seniority", (posting.seniority,), exclusions.seniority),
            ("sectors", (posting.sector,), exclusions.sectors),
        )
    )
    if excluded is not None:
        return excluded

    small = _too_small(posting.employee_range, exclusions.min_employees)
    if small is not None:
        return Exclusion(rule="min_employees", matched=small)

    excluded = _first_term_exclusion(
        (
            ("technologies", (posting.title, posting.description), exclusions.technologies),
            ("description_keywords", (posting.description,), exclusions.description_keywords),
        )
    )
    if excluded is not None:
        return excluded

    if posting.description is not None:
        language = _required_language(posting.description, criteria.languages.accepted)
        if language is not None:
            return Exclusion(rule="languages", matched=language)
    return None


def _first_term_exclusion(
    rules: tuple[tuple[str, tuple[str | None, ...], list[TermGroup]], ...],
) -> Exclusion | None:
    """Devuelve la `Exclusion` de la primera regla con coincidencia, o `None`."""
    for rule, texts, terms in rules:
        matched = _first_match(texts, terms)
        if matched is not None:
            return Exclusion(rule=rule, matched=matched)
    return None


def _too_small(employee_range: str | None, minimum: int | None) -> str | None:
    """Devuelve el rango si su máximo es menor que el mínimo; `None` si no descarta."""
    if minimum is None or employee_range is None:
        return None
    ceiling = _employee_ceiling(employee_range)
    if ceiling is not None and ceiling < minimum:
        return employee_range
    return None


def _employee_ceiling(range_text: str) -> int | None:
    """Devuelve el máximo de un rango de empleados, o `None` si no tiene o no se entiende.

    Lee `a-b` (devuelve `b`) y un entero suelto. Un rango con `+` no tiene máximo.
    """
    text = range_text.replace(",", "").strip()
    if text.endswith("+"):
        return None
    upper = text.rsplit("-", 1)[-1]
    return int(upper) if upper.isascii() and upper.isdigit() else None


def _first_match(texts: Iterable[str | None], groups: Iterable[TermGroup]) -> str | None:
    """Devuelve el primer término de un grupo cuyo algún término aparece en los textos.

    Los textos `None` se ignoran. Devuelve el primer término del grupo que coincide,
    tal como está en los criterios.
    """
    present = [text for text in texts if text is not None]
    for group in groups:
        if any(contains_term(text, term) for term in group for text in present):
            return group[0]
    return None


def _required_language(description: str, accepted: Iterable[str]) -> str | None:
    """Devuelve el nombre del primer idioma no aceptado que una frase pide como requisito.

    Una frase con marca de extra no descarta, aunque tenga también marca de requisito.
    """
    allowed = accepted_languages(accepted)
    rejected = [language for language in LANGUAGES if language not in allowed]
    for sentence in split_sentences(description):
        if _has_any(sentence, EXTRA_MARKS) or not _has_any(sentence, REQUIREMENT_MARKS):
            continue
        for language in rejected:
            for name in language.names:
                if contains_term(sentence, name):
                    return name
    return None


def _has_any(sentence: str, marks: Iterable[str]) -> bool:
    return any(contains_term(sentence, mark) for mark in marks)
