"""Casos de uso sobre el estado de las ofertas."""

import re
from datetime import datetime
from urllib.parse import parse_qsl, urlsplit

from job_helper.application.daily_steps import SIMILARITY_THRESHOLD
from job_helper.application.offer_results import MarkResult, ReopenResult, SimilarOffersResult
from job_helper.application.ports import OfferStateStore, SemanticMemory
from job_helper.domain.models import OfferRecord, OfferState
from job_helper.shared.errors import InvalidJobRefError, SemanticMemoryError

_VIEW_ID = re.compile(r"/jobs/view/(?:[^/?#]*?-)?(\d+)")
_LINKEDIN_HOSTS = ("linkedin.com",)


def offer_url(job_id: str) -> str:
    """URL de la página de una oferta de LinkedIn."""
    return f"https://www.linkedin.com/jobs/view/{job_id}/"


def parse_job_ref(ref: str) -> str:
    """Id de una oferta a partir de un id numérico o de una URL de oferta de LinkedIn.

    La URL puede ser `/jobs/view/<id>`, `/jobs/view/<slug>-<id>` o llevar `currentJobId=<id>`.
    Cualquier otra cosa lanza `InvalidJobRefError`.
    """
    if ref.isascii() and ref.isdigit():
        return ref
    if not ref or ref != ref.strip() or any(char.isspace() for char in ref):
        raise InvalidJobRefError(ref)
    parts = urlsplit(ref if "//" in ref else f"//{ref}")
    host = (parts.hostname or "").lower()
    if not any(host == base or host.endswith(f".{base}") for base in _LINKEDIN_HOSTS):
        raise InvalidJobRefError(ref)
    match = _VIEW_ID.search(parts.path)
    if match:
        return match.group(1)
    for key, value in parse_qsl(parts.query):
        if key == "currentJobId" and value.isascii() and value.isdigit():
            return value
    raise InvalidJobRefError(ref)


def mark_offer(
    store: OfferStateStore,
    memory: SemanticMemory,
    ref: str,
    state: OfferState,
    at: datetime,
) -> MarkResult:
    """Marca la oferta en el almacén y después actualiza su estado en la memoria.

    Si no estaba en el almacén, la crea. Un fallo de la memoria no deshace el almacén.
    """
    job_id = parse_job_ref(ref)
    record = store.mark(job_id, state, at)
    try:
        found = memory.set_state(job_id, state)
    except SemanticMemoryError:
        return MarkResult(record, "unavailable")
    return MarkResult(record, "updated" if found else "missing")


def reopen_offer(store: OfferStateStore, memory: SemanticMemory, ref: str) -> ReopenResult:
    """Borra la oferta del almacén y de la memoria para que se abra y puntúe de nuevo.

    `removed` es `False` si no estaba en el almacén. Un fallo de la memoria no deshace el almacén.
    """
    job_id = parse_job_ref(ref)
    removed = store.reopen(job_id)
    try:
        memory.remove(job_id)
    except SemanticMemoryError:
        return ReopenResult(job_id, removed, memory_ok=False)
    return ReopenResult(job_id, removed, memory_ok=True)


def list_offers(store: OfferStateStore, state: OfferState | None = None) -> list[OfferRecord]:
    """Ofertas del almacén, filtradas por estado si se da, la más reciente primero."""
    return store.list_offers(state)


def find_similar_offers(memory: SemanticMemory, ref: str, *, limit: int) -> SimilarOffersResult:
    """Ofertas guardadas en la memoria parecidas a la dada, de cualquier estado y sin umbral.

    Lanza `InvalidJobRefError` si la referencia no es válida. No captura
    `SemanticMemoryError`.
    """
    job_id = parse_job_ref(ref)
    related = memory.similar_to(job_id, limit=limit)
    offers = None if related is None else tuple(related)
    return SimilarOffersResult(job_id, offers, SIMILARITY_THRESHOLD)
