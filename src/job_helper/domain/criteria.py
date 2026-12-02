"""Criterios de búsqueda, exclusión y puntuación (`config/criteria.yaml`)."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from job_helper.domain.languages import is_known_language


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Search(_Frozen):
    """Una búsqueda: palabras clave, ubicación y modalidades de trabajo."""

    keywords: str
    location: str
    workplace: list[str]


class Exclusions(_Frozen):
    """Términos que descartan una oferta. Cada lista vale vacía si falta."""

    title_keywords: list[str] = Field(default_factory=list)
    description_keywords: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    seniority: list[str] = Field(default_factory=list)
    companies: list[str] = Field(default_factory=list)
    sectors: list[str] = Field(default_factory=list)
    contract_types: list[str] = Field(default_factory=list)


class Languages(_Frozen):
    """Idiomas que la persona acepta como requisito de una oferta."""

    accepted: list[str] = Field(min_length=1)

    @field_validator("accepted")
    @classmethod
    def _in_vocabulary(cls, value: list[str]) -> list[str]:
        unknown = [name for name in value if not is_known_language(name)]
        if unknown:
            raise ValueError(f"idiomas fuera del vocabulario: {', '.join(unknown)}")
        return value


class RubricWeights(_Frozen):
    """Peso de cada nota parcial. Enteros no negativos que suman 100."""

    stack: int = Field(ge=0)
    seniority: int = Field(ge=0)
    workplace_location: int = Field(ge=0)
    salary: int = Field(ge=0)
    company_trust: int = Field(ge=0)
    company_size: int = Field(ge=0)

    @model_validator(mode="after")
    def _sum_is_100(self) -> Self:
        total = sum(self.model_dump().values())
        if total != 100:
            raise ValueError(f"los pesos deben sumar 100 y suman {total}")
        return self


class Rubric(_Frozen):
    weights: RubricWeights


class Thresholds(_Frozen):
    """Nota mínima (0–100) y cuántas ofertas entran en la shortlist."""

    min_score: float = Field(ge=0, le=100)
    top_n: int = Field(ge=1)


class Limits(_Frozen):
    """Topes de trabajo por ejecución."""

    max_searches: int = Field(ge=1)
    max_cards_per_search: int = Field(ge=1)
    max_jobs_opened: int = Field(ge=1)
    max_company_pages: int = Field(ge=1)


class IntRange(_Frozen):
    """Rango de enteros no negativos con `min <= max`."""

    min: int = Field(ge=0)
    max: int = Field(ge=0)

    @model_validator(mode="after")
    def _min_not_above_max(self) -> Self:
        if self.min > self.max:
            raise ValueError(f"min ({self.min}) no puede ser mayor que max ({self.max})")
        return self


class LongPause(_Frozen):
    """Pausa larga cada cierto número de ofertas abiertas."""

    every_n_opens: int = Field(ge=1)
    seconds: IntRange


class Pacing(_Frozen):
    """Ritmo de las acciones en el navegador."""

    typing_ms_per_char: IntRange
    between_actions_s: IntRange
    long_pause: LongPause


class Criteria(_Frozen):
    """Criterios completos de la búsqueda diaria."""

    searches: list[Search]
    exclusions: Exclusions
    languages: Languages
    rubric: Rubric
    thresholds: Thresholds
    limits: Limits
    pacing: Pacing
