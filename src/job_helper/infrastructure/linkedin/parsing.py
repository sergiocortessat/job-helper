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


def parse_detail(posting: JobPosting, raw: Mapping[str, Any]) -> JobPosting:
    """Completa una oferta con el detalle de su página."""
    description = _text(raw.get("description"))
    if description is None:
        raise PageStructureError("detalle de la oferta", ["description"])
    criteria = raw.get("criteria") or {}
    return posting.model_copy(
        update={
            "description": description,
            "seniority": _text(criteria.get("Seniority level")),
            "contract_type": _text(criteria.get("Employment type")),
            "sector": _text(criteria.get("Industries")),
            "salary_text": _text(raw.get("salary")),
            "is_repost": posting.is_repost or _is_repost(raw.get("flags")),
            "company_url": posting.company_url or _text(raw.get("company_url")),
        }
    )


def parse_company(raw: Mapping[str, Any] | None) -> CompanySignals:
    """Convierte la sección «About» de una empresa en `CompanySignals`."""
    if raw is None:
        raise PageStructureError("página de empresa", ["about"])
    labels = [str(label).strip() for label in raw.get("labels") or []]
    employee_range = None
    founded_year = None
    for label in labels:
        if employee_range is None and (match := _EMPLOYEES.search(label)):
            employee_range = match.group(1)
        if founded_year is None and (match := _FOUNDED.search(label)):
            founded_year = int(match.group(1))
    return CompanySignals(
        verified="Verified" in labels,
        employee_range=employee_range,
        founded_year=founded_year,
    )
