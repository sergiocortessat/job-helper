"""Total ponderado de una oferta y ranking de la shortlist."""

from collections.abc import Iterable

from job_helper.domain.criteria import RubricWeights, Thresholds
from job_helper.domain.models import RankedJob, SubScores

_SUBSCORE_FIELDS: tuple[str, ...] = (
    "stack",
    "seniority",
    "workplace_location",
    "salary",
    "company_trust",
    "company_size",
)


def weighted_total(subscores: SubScores, weights: RubricWeights) -> float:
    """Devuelve el total de 0 a 100: `10 × Σ(peso × nota) / Σ(pesos)`.

    Solo cuentan las notas presentes: si `salary` es `None`, su peso sale de la suma
    y el resto se renormaliza. Si los pesos que quedan suman 0, el total es 0.
    """
    weighted_sum = 0.0
    weight_sum = 0
    for field in _SUBSCORE_FIELDS:
        score: float | None = getattr(subscores, field)
        if score is None:
            continue
        weight: int = getattr(weights, field)
        weighted_sum += weight * score
        weight_sum += weight
    if weight_sum == 0:
        return 0.0
    return 10 * weighted_sum / weight_sum


def rank(candidates: Iterable[RankedJob], thresholds: Thresholds) -> list[RankedJob]:
    """Devuelve como mucho `top_n` ofertas con `total >= min_score`, de mayor a menor.

    A igual total se conserva el orden de entrada. Puede devolver menos de `top_n`
    o ninguna.
    """
    passing = [job for job in candidates if job.total >= thresholds.min_score]
    passing.sort(key=lambda job: job.total, reverse=True)
    return passing[: thresholds.top_n]
