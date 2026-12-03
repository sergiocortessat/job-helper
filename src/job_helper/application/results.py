"""Resultado de una ejecución diaria, sin entidades de dominio dentro."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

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


@dataclass(frozen=True)
class ScoreFailure:
    """Una oferta que el modelo no pudo puntuar."""

    job_id: str
    title: str
    code: str


@dataclass(frozen=True)
class RunWarning:
    """Un aviso de la ejecución: algo se saltó o no se pudo leer y el día siguió."""

    kind: Literal["empty_search", "skipped_card", "skipped_job", "company_unreadable"]
    subject: str
    missing: tuple[str, ...]


@dataclass(frozen=True)
class SearchResult:
    """Lo que devuelve una búsqueda: las tarjetas leídas y los avisos de las saltadas."""

    cards: tuple[JobPosting, ...]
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


_WARNING_TEXT: dict[str, str] = {
    "empty_search": "Búsqueda sin tarjetas",
    "skipped_card": "Tarjeta saltada",
    "skipped_job": "Oferta saltada",
    "company_unreadable": "Empresa ilegible",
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
