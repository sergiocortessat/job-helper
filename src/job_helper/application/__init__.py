"""Casos de uso y puertos."""

from job_helper.application.offer_state import offer_url
from job_helper.application.ports import (
    JobSource,
    OfferStateStore,
    RunBlock,
    RunLog,
    Scorer,
    SeenStore,
    SemanticMemory,
    ShortlistWriter,
)
from job_helper.application.results import (
    CardOrigin,
    DailyResult,
    Discard,
    MarkResult,
    RelatedOffer,
    ReopenResult,
    RunRecord,
    RunWarning,
    ScoreFailure,
    SearchResult,
    ShortlistEntry,
    SimilarOffer,
    SimilarOffersResult,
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
    "MarkResult",
    "OfferStateStore",
    "RelatedOffer",
    "ReopenResult",
    "RunBlock",
    "RunLog",
    "RunRecord",
    "RunWarning",
    "ScoreFailure",
    "SearchResult",
    "Scorer",
    "SeenStore",
    "SemanticMemory",
    "ShortlistEntry",
    "ShortlistWriter",
    "SimilarOffer",
    "SimilarOffersResult",
    "TopPosition",
    "offer_url",
    "warning_lines",
]
