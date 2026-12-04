"""Criterios de búsqueda, exclusión y puntuación (`config/criteria.yaml`)."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from job_helper.domain.languages import is_known_language
from job_helper.domain.workplace import WORKPLACES, to_workplace
from job_helper.shared.text import normalize


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Search(_Frozen):
    """Una búsqueda: palabras clave, ubicación y modalidades de trabajo."""

    keywords: str
    location: str
    workplace: tuple[str, ...] = Field(min_length=1)

    @field_validator("workplace", mode="before")
    @classmethod
    def _to_canonical(cls, value: object) -> object:
        if not isinstance(value, list | tuple):
            return value
        canonical: list[str] = []
        for item in value:
            if not isinstance(item, str):
                return value
            translated = to_workplace(item)
            if translated is None:
                raise ValueError(
                    f"modalidad desconocida: {item!r}; valores aceptados: {', '.join(WORKPLACES)}"
                )
            if translated not in canonical:
                canonical.append(translated)
        return canonical


TermGroup = tuple[str, ...]


class Exclusions(_Frozen):
    """Términos que descartan una oferta. Cada lista vale vacía si falta.

    Cada entrada es un término o una lista no vacía de sinónimos (un grupo). Se
    normaliza a una tupla: un término suelto es un grupo de uno.
    """

    title_keywords: list[TermGroup] = Field(default_factory=list)
    description_keywords: list[TermGroup] = Field(default_factory=list)
    technologies: list[TermGroup] = Field(default_factory=list)
    seniority: list[TermGroup] = Field(default_factory=list)
    companies: list[TermGroup] = Field(default_factory=list)
    sectors: list[TermGroup] = Field(default_factory=list)
    contract_types: list[TermGroup] = Field(default_factory=list)

    @field_validator(
        "title_keywords",
        "description_keywords",
        "technologies",
        "seniority",
        "companies",
        "sectors",
        "contract_types",
        mode="before",
    )
    @classmethod
    def _entries_to_groups(cls, value: object) -> object:
        if not isinstance(value, list | tuple):
            return value
        groups: list[object] = []
        for entry in value:
            group = (entry,) if isinstance(entry, str) else entry
            if isinstance(group, list | tuple):
                if not group:
                    raise ValueError("un grupo de términos no puede estar vacío")
                if any(isinstance(term, str) and not term.strip() for term in group):
                    raise ValueError("un término no puede estar vacío")
                group = tuple(group)
            groups.append(group)
        return groups


class LocationGroup(_Frozen):
    """Una ubicación con sus alias y los `geoId` de LinkedIn que se buscan.

    LinkedIn solo filtra la ubicación por `geoId`, un número que aparece en la URL de
    sus resultados (`geoId=91000000` es European Union).
    """

    aliases: tuple[str, ...] = ()
    geo_id: tuple[int, ...] = Field(min_length=1)

    @field_validator("geo_id", mode="before")
    @classmethod
    def _geo_id_to_tuple(cls, value: object) -> object:
        return (value,) if isinstance(value, int | str) else value

    @field_validator("geo_id")
    @classmethod
    def _positive(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if any(number <= 0 for number in value):
            raise ValueError("un geo_id es un número positivo")
        return value

    @field_validator("aliases")
    @classmethod
    def _no_blank_text(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if any(not text.strip() for text in value):
            raise ValueError("un texto no puede estar vacío")
        return value


class ResolvedSearch(_Frozen):
    """Una búsqueda con su ubicación ya traducida a un `geoId` de LinkedIn."""

    keywords: str
    location: str
    geo_id: int
    workplace: tuple[str, ...]
    posted_within_days: int | None = None


def _location_key(text: str) -> str:
    return normalize(text).strip()


def _location_index(locations: dict[str, LocationGroup]) -> dict[str, tuple[int, ...]]:
    index: dict[str, tuple[int, ...]] = {}
    for name, group in locations.items():
        for text in (name, *group.aliases):
            index.setdefault(_location_key(text), group.geo_id)
    return index


def _unknown_locations(searches: list[Search], locations: dict[str, LocationGroup]) -> list[str]:
    index = _location_index(locations)
    return [search.location for search in searches if _location_key(search.location) not in index]


def _resolve(
    searches: list[Search],
    locations: dict[str, LocationGroup],
    posted_within_days: int | None = None,
) -> list[ResolvedSearch]:
    index = _location_index(locations)
    return [
        ResolvedSearch(
            keywords=search.keywords,
            location=search.location,
            geo_id=geo_id,
            workplace=search.workplace,
            posted_within_days=posted_within_days,
        )
        for search in searches
        for geo_id in index.get(_location_key(search.location), ())
    ]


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
    locations: dict[str, LocationGroup] = Field(default_factory=dict)
    posted_within_days: StrictInt | None = Field(default=None, ge=1)

    @field_validator("locations")
    @classmethod
    def _no_repeated_alias(cls, value: dict[str, LocationGroup]) -> dict[str, LocationGroup]:
        owners: dict[str, str] = {}
        for name, group in value.items():
            for text in {_location_key(t): t for t in (name, *group.aliases)}.values():
                owner = owners.setdefault(_location_key(text), name)
                if owner != name:
                    raise ValueError(
                        f"el texto {text!r} aparece en dos grupos: {owner!r} y {name!r}"
                    )
        return value

    @model_validator(mode="after")
    def _locations_are_known(self) -> Self:
        unknown = _unknown_locations(self.searches, self.locations)
        if unknown:
            names = ", ".join(repr(text) for text in unknown)
            raise ValueError(
                f"ubicaciones sin grupo en locations: {names}; "
                "añade cada una como nombre o alias de un grupo con su geo_id"
            )
        return self

    @model_validator(mode="after")
    def _within_search_budget(self) -> Self:
        total = len(_resolve(self.searches, self.locations, self.posted_within_days))
        if total > self.limits.max_searches:
            raise ValueError(
                f"las búsquedas suman {total} y limits.max_searches es {self.limits.max_searches}"
            )
        return self


def resolve_searches(criteria: Criteria) -> list[ResolvedSearch]:
    """Una búsqueda por cada par (búsqueda, `geoId` de su grupo), en orden."""
    return _resolve(criteria.searches, criteria.locations, criteria.posted_within_days)
