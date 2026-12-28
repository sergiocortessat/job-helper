"""Caso de uso: marcar una oferta."""

from datetime import datetime

from job_helper.application.offer_results import MarkResult, to_summary
from job_helper.application.ports import OfferStateStore, SemanticMemory
from job_helper.domain.models import OfferState
from job_helper.shared.errors import SemanticMemoryError


def mark_offer(
    store: OfferStateStore,
    memory: SemanticMemory,
    *,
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
