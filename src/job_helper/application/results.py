"""Resultado de una ejecución diaria, sin entidades de dominio dentro."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

# Reexportado a propósito: la presentación toma SCORE_NAMES de aquí sin importar `domain`.
from job_helper.domain.models import SCORE_NAMES as SCORE_NAMES
from job_helper.domain.models import JobPosting, OfferRecord, OfferState
from job_helper.shared.text import truncated_similarity

UNCITED_MARK = "sin cita de la oferta"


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
class RelatedOffer:
    """Una oferta guardada en la memoria, de cualquier estado, y su parecido con otra."""

    job_id: str
    title: str
    company: str
    state: OfferState
    score: float


@dataclass(frozen=True)
class SimilarOffersResult:
    """Resultado de buscar las ofertas parecidas a una guardada.

    `offers` es `None` si la oferta no está en la memoria. `threshold` es el umbral de
    «Parecida a», que esta búsqueda no aplica.
    """

    job_id: str
    offers: tuple[RelatedOffer, ...] | None
    threshold: float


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


@dataclass(frozen=True)
class RunRecord:
    """Una ejecución tal como se registra: una línea de `data/runs.jsonl`."""

    started_at: datetime
    finished_at: datetime
    pages: tuple[str, ...]
    limits: Mapping[str, int]
    limits_reached: tuple[str, ...]
    signal: str | None
    outcome: Literal["completed", "blocked", "error"]
    error_code: str | None
    unopened_by_limit: int | None
    top: tuple[TopPosition, ...]


_WARNING_TEXT: dict[str, str] = {
    "empty_search": "Búsqueda sin tarjetas",
    "skipped_card": "Tarjeta saltada",
    "skipped_job": "Oferta saltada",
    "memory_unavailable": "Memoria semántica no disponible",
}


def warning_lines(warnings: Sequence[RunWarning]) -> list[str]:
    """Líneas del bloque «Avisos»: los recuentos y una línea por aviso."""
    cards = sum(1 for warning in warnings if warning.kind == "skipped_card")
    jobs = sum(1 for warning in warnings if warning.kind == "skipped_job")
    lines = [f"Tarjetas saltadas: {cards}. Ofertas saltadas: {jobs}."]
    for warning in warnings:
        line = f"{_WARNING_TEXT[warning.kind]}: {warning.subject}"
        if warning.missing:
            line += f" (falta: {', '.join(warning.missing)})"
        elif warning.kind == "empty_search":
            line += " (puede que no haya ofertas o que LinkedIn haya cambiado la página)"
        lines.append(line)
    return lines


_STATE_LABELS = {"applied": "aplicada", "rejected": "rechazada"}


def similar_line(similar: RelatedOffer) -> str:
    """Línea «Parecida a» de una oferta parecida, sin el guion de lista ni escapes."""
    state = _STATE_LABELS[similar.state]
    return f"Parecida a: {similar.title} ({state}, {truncated_similarity(similar.score)})"


@dataclass(frozen=True)
class MarkResult:
    """Resultado de `mark applied|rejected`: el registro y qué pasó con la memoria."""

    record: OfferRecord
    memory: Literal["updated", "missing", "unavailable"]


@dataclass(frozen=True)
class ReopenResult:
    """Resultado de `mark reopen`: la oferta, si estaba en el almacén y si la memoria quedó al día.

    `job_id` es el id de la oferta que salió de la referencia.
    """

    job_id: str
    removed: bool
    memory_ok: bool
