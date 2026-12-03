"""Resultado de una ejecución diaria, sin entidades de dominio dentro."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal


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
