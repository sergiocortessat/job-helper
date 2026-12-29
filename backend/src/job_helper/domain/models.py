"""Modelos del dominio: la oferta, las notas y el resultado."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCORE_NAMES: tuple[str, ...] = (
    "stack",
    "seniority",
    "workplace_location",
    "salary",
    "company_size",
)


class JobPosting(BaseModel):
    """Una oferta de empleo.

    `description`, `salary_text`, `seniority`, `contract_type` y `sector` valen `None`
    mientras la oferta no se ha abierto (fase tarjeta): significa «aún no leído».
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    title: str
    company: str
    location: str
    workplace: str
    description: str | None = None
    salary_text: str | None = None
    seniority: str | None = None
    contract_type: str | None = None
    sector: str | None = None
    is_repost: bool
    url: str
    company_url: str | None = None
    employee_range: str | None = None


class SubScores(BaseModel):
    """Notas parciales de una oferta, de 0 a 10. `salary` es `None` si no hay salario.
    `uncited` nombra las notas sin cita literal de la oferta."""

    model_config = ConfigDict(frozen=True)

    stack: float = Field(ge=0, le=10)
    seniority: float = Field(ge=0, le=10)
    workplace_location: float = Field(ge=0, le=10)
    salary: float | None = Field(ge=0, le=10)
    company_size: float = Field(ge=0, le=10)
    reasons: dict[str, str] = Field(default_factory=dict)
    uncited: tuple[str, ...] = ()


class Exclusion(BaseModel):
    """La regla que descarta una oferta y el término que coincidió."""

    model_config = ConfigDict(frozen=True)

    rule: str
    matched: str


class RankedJob(BaseModel):
    """Una oferta con su total ponderado y sus notas parciales."""

    model_config = ConfigDict(frozen=True)

    posting: JobPosting
    total: float
    subscores: SubScores


OfferState = Literal["seen", "discarded", "scored", "applied", "rejected"]


class OfferRecord(BaseModel):
    """El estado guardado de una oferta.

    `marked_at` solo existe si la persona la marcó; `score` y `excluded_rule` valen `None`
    mientras no se hayan dado; `title`, `company` y `url` valen `None` si no se conocen.
    """

    model_config = ConfigDict(frozen=True)

    job_id: str
    state: OfferState
    first_seen: datetime
    marked_at: datetime | None = None
    score: float | None = None
    excluded_rule: str | None = None
    title: str | None = None
    company: str | None = None
    url: str | None = None
