"""Puntuación de una oferta: total ponderado y registro."""

from datetime import datetime

from job_helper.application.ports import SeenStore
from job_helper.domain.criteria import Criteria
from job_helper.domain.models import JobPosting, RankedJob, SubScores
from job_helper.domain.rubric import weighted_total


def to_ranked(
    posting: JobPosting,
    subscores: SubScores,
    *,
    criteria: Criteria,
    store: SeenStore,
    run_at: datetime,
) -> RankedJob:
    """Calcula el total ponderado y registra la oferta con su puntuación."""
    total = weighted_total(subscores, criteria.rubric.weights)
    store.record(
        posting.job_id,
        score=total,
        excluded_rule=None,
        seen_at=run_at,
        title=posting.title,
        company=posting.company,
        url=posting.url,
    )
    return RankedJob(posting=posting, total=total, subscores=subscores)
