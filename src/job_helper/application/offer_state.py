"""Casos de uso sobre el estado de las ofertas."""

from datetime import datetime

from job_helper.application.daily_steps import SIMILARITY_THRESHOLD
from job_helper.application.offer_results import (
    MarkResult,
    OfferSummary,
    ReopenResult,
    SimilarOffersResult,
    to_summary,
)
from job_helper.application.ports import OfferStateStore, SemanticMemory
from job_helper.domain.models import OfferState
from job_helper.shared.errors import SemanticMemoryError


def mark_offer(
    store: OfferStateStore,
    memory: SemanticMemory,
    job_id: str,
    state: OfferState,
    at: datetime,
) -> MarkResult:
    """Marca la oferta en el almacén y después actualiza su estado en la memoria.

    Si no estaba en el almacén, la crea. Un fallo de la memoria no deshace el almacén.
    """
    record = to_summary(store.mark(job_id, state, at))
    try:
        found = memory.set_state(job_id, state)
    except SemanticMemoryError:
        return MarkResult(record, "unavailable")
    return MarkResult(record, "updated" if found else "missing")


def reopen_offer(store: OfferStateStore, memory: SemanticMemory, job_id: str) -> ReopenResult:
    """Borra la oferta del almacén y de la memoria para que se abra y puntúe de nuevo.

    `removed` es `False` si no estaba en el almacén. Un fallo de la memoria no deshace el almacén.
    """
    removed = store.reopen(job_id)
    try:
        memory.remove(job_id)
    except SemanticMemoryError:
        return ReopenResult(job_id, removed, memory_ok=False)
    return ReopenResult(job_id, removed, memory_ok=True)


def list_offers(store: OfferStateStore, state: OfferState | None = None) -> list[OfferSummary]:
    """Ofertas del almacén, filtradas por estado si se da, la más reciente primero."""
    return [to_summary(record) for record in store.list_offers(state)]


def find_similar_offers(memory: SemanticMemory, job_id: str, *, limit: int) -> SimilarOffersResult:
    """Ofertas guardadas en la memoria parecidas a la dada, de cualquier estado y sin umbral.

    No captura `SemanticMemoryError`.
    """
    related = memory.similar_to(job_id, limit=limit)
    offers = None if related is None else tuple(related)
    return SimilarOffersResult(job_id, offers, SIMILARITY_THRESHOLD)
