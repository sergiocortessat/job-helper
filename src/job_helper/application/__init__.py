"""Casos de uso y puertos."""

from job_helper.application.ports import (
    JobSource,
    RunBlock,
    RunLog,
    Scorer,
    SeenStore,
    ShortlistWriter,
)
from job_helper.application.results import (
    CardOrigin,
    DailyResult,
    Discard,
    RunRecord,
    RunWarning,
    ScoreFailure,
    SearchResult,
    ShortlistEntry,
    TopPosition,
    warning_lines,
)

__all__ = [
    "CardOrigin",
    "DailyResult",
    "Discard",
    "JobSource",
    "RunBlock",
    "RunLog",
    "RunRecord",
    "RunWarning",
    "ScoreFailure",
    "SearchResult",
    "Scorer",
    "SeenStore",
    "ShortlistEntry",
    "ShortlistWriter",
    "TopPosition",
    "warning_lines",
]
