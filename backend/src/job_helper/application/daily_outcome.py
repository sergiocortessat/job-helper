"""Resultado del día: ranking y lista final."""

from collections.abc import Mapping, Sequence
from datetime import datetime

from job_helper.application.daily_result import (
    CardOrigin,
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
    ShortlistEntry,
)
from job_helper.application.offer_results import RelatedOffer
from job_helper.domain.criteria import Criteria
from job_helper.domain.models import SCORE_NAMES, RankedJob
from job_helper.domain.rubric import rank


def finish(
    ranked: Sequence[RankedJob],
    *,
    criteria: Criteria,
    run_at: datetime,
    discards: Sequence[Discard],
    opened: int,
    already_seen: int,
    duplicates: int,
    limits_reached: Sequence[str],
    score_errors: Sequence[ScoreFailure],
    warnings: Sequence[RunWarning],
    origins: Mapping[str, CardOrigin],
    unopened_by_limit: int,
    similar: Mapping[str, Sequence[RelatedOffer]] | None = None,
) -> DailyResult:
    """Aplica el ranking y construye el resultado del día."""
    top = tuple(
        _entry(job, origins[job.posting.job_id], (similar or {}).get(job.posting.job_id, ()))
        for job in rank(ranked, criteria.thresholds)
    )
    return DailyResult(
        run_at=run_at,
        min_score=criteria.thresholds.min_score,
        top=top,
        discards=tuple(discards),
        opened=opened,
        already_seen=already_seen,
        duplicates=duplicates,
        limits_reached=tuple(limits_reached),
        score_errors=tuple(score_errors),
        warnings=tuple(warnings),
        unopened_by_limit=unopened_by_limit,
    )


def _entry(
    job: RankedJob, origin: CardOrigin, similar: Sequence[RelatedOffer] = ()
) -> ShortlistEntry:
    return ShortlistEntry(
        job_id=job.posting.job_id,
        title=job.posting.title,
        company=job.posting.company,
        url=job.posting.url,
        total=job.total,
        scores={name: getattr(job.subscores, name) for name in SCORE_NAMES},
        reasons=dict(job.subscores.reasons),
        uncited=tuple(job.subscores.uncited),
        position=origin.position,
        search=origin.search,
        similar=tuple(similar),
    )
