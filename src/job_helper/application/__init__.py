"""Casos de uso y puertos."""

from job_helper.application.ports import JobSource, Scorer, SeenStore, ShortlistWriter
from job_helper.application.results import (
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
    SearchResult,
    ShortlistEntry,
    warning_lines,
)

__all__ = [
    "DailyResult",
    "Discard",
    "JobSource",
    "RunWarning",
    "ScoreFailure",
    "SearchResult",
    "Scorer",
    "SeenStore",
    "ShortlistEntry",
    "ShortlistWriter",
    "warning_lines",
]
