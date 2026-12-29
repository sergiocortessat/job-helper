"""Caso de uso: reabrir una oferta."""

from job_helper.application.offer_results import ReopenResult
from job_helper.application.ports import OfferStateStore, SemanticMemory
from job_helper.shared.errors import SemanticMemoryError


def reopen_offer(store: OfferStateStore, memory: SemanticMemory, *, job_id: str) -> ReopenResult:
    """Borra la oferta del almacén y de la memoria para que se abra y puntúe de nuevo.

    `removed` es `False` si no estaba en el almacén. Un fallo de la memoria no deshace el almacén.
    """
    removed = store.reopen(job_id)
    try:
        memory.remove(job_id)
    except SemanticMemoryError:
        return ReopenResult(job_id, removed, memory_ok=False)
    return ReopenResult(job_id, removed, memory_ok=True)
