"""Caso de uso: buscar ofertas parecidas en la memoria."""

from job_helper.application.marked_similarity import SIMILARITY_THRESHOLD
from job_helper.application.offer_results import SimilarOffersResult
from job_helper.application.ports import SemanticMemory


def find_similar_offers(memory: SemanticMemory, job_id: str, *, limit: int) -> SimilarOffersResult:
    """Ofertas guardadas en la memoria parecidas a la dada, de cualquier estado y sin umbral.

    No captura `SemanticMemoryError`.
    """
    related = memory.similar_to(job_id, limit=limit)
    offers = None if related is None else tuple(related)
    return SimilarOffersResult(job_id, offers, SIMILARITY_THRESHOLD)
