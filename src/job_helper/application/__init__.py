"""Casos de uso y puertos."""

from job_helper.application.ports import JobSource, Scorer, SeenStore, ShortlistWriter
from job_helper.application.results import DailyResult, Discard, ScoreFailure, ShortlistEntry

__all__ = [
    "DailyResult",
    "Discard",
    "JobSource",
    "ScoreFailure",
    "Scorer",
    "SeenStore",
    "ShortlistEntry",
    "ShortlistWriter",
]
