"""Traducción de lo que leen los scripts de la página a modelos del dominio. Funciones puras."""

import re
from collections.abc import Mapping
from typing import Any

from job_helper.domain.models import CompanySignals, JobPosting
from job_helper.domain.workplace import to_workplace
from job_helper.infrastructure.linkedin.urls import job_url
from job_helper.shared.errors import PageStructureError

_TRAILING_LABEL = re.compile(r"\s*\(([^()]*)\)\s*$")
_EMPLOYEES = re.compile(r"([\d,]+(?:-[\d,]+)?\+?) employees")
_FOUNDED = re.compile(r"Founded (\d{4})")
_YEAR = re.compile(r"^(\d{4})$")
_SALARY = re.compile(
    r"[$€£]|\b(?:EUR|USD|GBP|PLN|CHF)\b|/(?:yr|hr|mo)\b|\bper (?:year|hour|month)\b",
    re.IGNORECASE,
)
_NOT_SECTOR = re.compile(r"followers|employees|on LinkedIn", re.IGNORECASE)
_VERIFIED = {"Verified", "Verified page"}
EMPLOYMENT_TYPES = frozenset(
    {"Full-time", "Part-time", "Contract", "Temporary", "Internship", "Volunteer", "Other"}
)
SENIORITY_LEVELS = frozenset(
    {"Internship", "Entry level", "Associate", "Mid-Senior level", "Director", "Executive"}
)


def _text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _is_repost(flags: Any) -> bool:
    return any(str(flag).strip().startswith("Reposted") for flag in flags or [])


def _split_location(location: str) -> tuple[str, str]:
    """Separa la ubicación de la modalidad entre paréntesis al final, si se reconoce."""
    match = _TRAILING_LABEL.search(location)
    if match:
        workplace = to_workplace(match.group(1))
        if workplace is not None:
            return location[: match.start()].strip(), workplace
    return location.strip(), ""


def parse_card(raw: Mapping[str, Any]) -> JobPosting:
    """Convierte una tarjeta de resultados en un `JobPosting` en fase tarjeta."""
    job_id = _text(raw.get("job_id"))
    title = _text(raw.get("title"))
    company = _text(raw.get("company"))
    missing = [
        name
        for name, value in (("job_id", job_id), ("title", title), ("company", company))
        if value is None
    ]
    if missing or job_id is None or title is None or company is None:
        raise PageStructureError("tarjeta de resultados", missing)
    location, from_location = _split_location(_text(raw.get("location")) or "")
    label = _text(raw.get("workplace"))
    workplace = (to_workplace(label) if label else None) or from_location
    return JobPosting(
        job_id=job_id,
        title=title,
        company=company,
        location=location,
        workplace=workplace,
        is_repost=_is_repost(raw.get("flags")),
        url=job_url(job_id),
        company_url=_text(raw.get("company_url")),
    )


def _first(values: list[str], accepted: frozenset[str]) -> str | None:
    return next((value for value in values if value in accepted), None)


def _sector(facts: list[str]) -> str | None:
    """Sector de la ficha «About the company»: el primer dato tras el nombre que no es un
    recuento (seguidores, empleados, miembros)."""
    return next((fact for fact in facts[1:] if not _NOT_SECTOR.search(fact)), None)


def parse_detail(posting: JobPosting, raw: Mapping[str, Any]) -> JobPosting:
    """Completa una oferta con el detalle de su página.

    `insights` son las etiquetas cortas de la cabecera (modalidad, tipo de contrato,
    salario, nivel); `company_facts`, los datos de la ficha «About the company».
    """
    description = _text(raw.get("description"))
    if description is None:
        raise PageStructureError("detalle de la oferta", ["description"])
    insights = [text for item in raw.get("insights") or [] if (text := _text(item))]
    facts = [text for item in raw.get("company_facts") or [] if (text := _text(item))]
    workplace = posting.workplace or next(
        (found for item in insights if (found := to_workplace(item))), ""
    )
    return posting.model_copy(
        update={
            "description": description,
            "workplace": workplace,
            "seniority": _first(insights, SENIORITY_LEVELS),
            "contract_type": _first(insights, EMPLOYMENT_TYPES),
            "sector": _sector(facts),
            "salary_text": next((item for item in insights if _SALARY.search(item)), None),
            "is_repost": posting.is_repost or _is_repost(raw.get("flags")),
            "company_url": posting.company_url or _text(raw.get("company_url")),
        }
    )


def parse_company(raw: Mapping[str, Any] | None) -> CompanySignals:
    """Convierte las líneas de la pestaña «About» de una empresa en `CompanySignals`.

    Acepta «Founded 2012» en una línea o «Founded» con el año en la línea siguiente.
    """
    if raw is None:
        raise PageStructureError("página de empresa", ["about"])
    labels = [str(label).strip() for label in raw.get("labels") or []]
    employee_range = None
    founded_year = None
    for index, label in enumerate(labels):
        if employee_range is None and (match := _EMPLOYEES.search(label)):
            employee_range = match.group(1)
        if founded_year is None and (match := _FOUNDED.search(label)):
            founded_year = int(match.group(1))
        if founded_year is None and label == "Founded" and index + 1 < len(labels):
            if match := _YEAR.match(labels[index + 1]):
                founded_year = int(match.group(1))
    return CompanySignals(
        verified=any(label in _VERIFIED for label in labels),
        employee_range=employee_range,
        founded_year=founded_year,
    )
