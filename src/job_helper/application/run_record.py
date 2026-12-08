"""Registro de una ejecución diaria."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from job_helper.application.daily_result import TopPosition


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
