"""Casos de uso y puertos."""

from job_helper.application.offer_state import offer_url
from job_helper.application.ports import (
    JobSource,
    OfferStateStore,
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
from job_helper.domain.models import OfferRecord

__all__ = [
    "OfferRecord",
    "CardOrigin",
    "DailyResult",
    "Discard",
    "JobSource",
    "OfferStateStore",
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
    "offer_url",
    "warning_lines",
]
