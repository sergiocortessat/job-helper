"""Modelos del dominio: la oferta, las señales de la empresa, las notas y el resultado."""

from pydantic import BaseModel, ConfigDict, Field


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


class CompanySignals(BaseModel):
    """Lo que se sabe de la empresa que publica la oferta. Todo es opcional."""

    model_config = ConfigDict(frozen=True)

    verified: bool | None = None
    employee_range: str | None = None
    founded_year: int | None = None
    looks_like_agency: bool | None = None


class SubScores(BaseModel):
    """Notas parciales de una oferta, de 0 a 10. `salary` es `None` si no hay salario."""

    model_config = ConfigDict(frozen=True)

    stack: float = Field(ge=0, le=10)
    seniority: float = Field(ge=0, le=10)
    workplace_location: float = Field(ge=0, le=10)
    salary: float | None = Field(ge=0, le=10)
    company_trust: float = Field(ge=0, le=10)
    company_size: float = Field(ge=0, le=10)
    reasons: dict[str, str] = Field(default_factory=dict)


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
