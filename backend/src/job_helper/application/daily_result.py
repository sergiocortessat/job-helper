"""Resultado de una ejecución diaria, sin entidades de dominio dentro."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from job_helper.application.offer_results import RelatedOffer

# Reexportado a propósito: la presentación toma SCORE_NAMES de aquí sin importar `domain`.
from job_helper.domain.models import SCORE_NAMES as SCORE_NAMES
from job_helper.domain.models import JobPosting


@dataclass(frozen=True)
class Discard:
    """Una oferta descartada por una regla de exclusión."""

    job_id: str
    title: str
    company: str
    phase: Literal["card", "full"]
    rule: str
    matched: str


@dataclass(frozen=True)
class ShortlistEntry:
    """Una oferta del top con su total, sus notas y sus motivos."""

    job_id: str
    title: str
    company: str
    url: str
    total: float
    scores: Mapping[str, float | None]
    reasons: Mapping[str, str]
    position: int
    search: str
    similar: tuple["RelatedOffer", ...] = ()
    uncited: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScoreFailure:
    """Una oferta que el modelo no pudo puntuar."""

    job_id: str
    title: str
    code: str


@dataclass(frozen=True)
class RunWarning:
    """Un aviso de la ejecución: algo se saltó o no se pudo leer y el día siguió."""

    kind: Literal["empty_search", "skipped_card", "skipped_job", "memory_unavailable"]
    subject: str
    missing: tuple[str, ...]


@dataclass(frozen=True)
class SearchResult:
    """Lo que devuelve una búsqueda: las tarjetas leídas, su posición y los avisos de las saltadas.

    `positions` va en paralelo a `cards`: el número de orden, desde 1, de cada tarjeta entre
    las que devolvió LinkedIn (las saltadas por rotas ocupan posición).
    """

    cards: tuple[JobPosting, ...]
    positions: tuple[int, ...]
    skipped: tuple[RunWarning, ...]


@dataclass(frozen=True)
class DailyResult:
    """Lo que produce el día: top, descartes y contadores."""

    run_at: datetime
    min_score: float
    top: tuple[ShortlistEntry, ...]
    discards: tuple[Discard, ...]
    opened: int
    already_seen: int
    duplicates: int
    limits_reached: tuple[str, ...]
    score_errors: tuple[ScoreFailure, ...]
    warnings: tuple[RunWarning, ...]
    unopened_by_limit: int


@dataclass(frozen=True)
class CardOrigin:
    """De dónde salió una tarjeta: su posición en los resultados y el texto de la búsqueda."""

    position: int
    search: str


@dataclass(frozen=True)
class TopPosition:
    """La posición de LinkedIn de una oferta del top, tal como se registra."""

    job_id: str
    position: int
    search: str
