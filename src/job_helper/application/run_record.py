"""Registro de una ejecución diaria."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from job_helper.application.daily_result import DailyResult, TopPosition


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


def build_run_record(
    *,
    started_at: datetime,
    finished_at: datetime,
    pages: Sequence[str],
    limits: Mapping[str, int],
    outcome: Literal["completed", "blocked", "error"],
    signal: str | None,
    error_code: str | None,
    result: DailyResult | None,
) -> RunRecord:
    """Construye el registro de la ejecución; sin `result` no hay top ni candidatas medidas."""
    top = (
        tuple(TopPosition(entry.job_id, entry.position, entry.search) for entry in result.top)
        if result is not None
        else ()
    )
    return RunRecord(
        started_at=started_at,
        finished_at=finished_at,
        pages=tuple(pages),
        limits=dict(limits),
        limits_reached=result.limits_reached if result is not None else (),
        signal=signal,
        outcome=outcome,
        error_code=error_code,
        unopened_by_limit=result.unopened_by_limit if result is not None else None,
        top=top,
    )
