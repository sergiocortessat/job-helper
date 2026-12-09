"""Ofertas aplicadas o rechazadas parecidas a una oferta."""

from job_helper.application.offer_results import RelatedOffer
from job_helper.application.ports import SemanticMemory
from job_helper.domain.models import JobPosting, OfferState

SIMILARITY_THRESHOLD = 0.8
MAX_SIMILAR = 3
MARKED_STATES: tuple[OfferState, ...] = ("applied", "rejected")


def similar_marked_offers(posting: JobPosting, memory: SemanticMemory) -> tuple[RelatedOffer, ...]:
    """Hasta `MAX_SIMILAR` ofertas aplicadas o rechazadas con similitud de `SIMILARITY_THRESHOLD`
    o más, la más parecida primero. Una oferta no es parecida a sí misma."""
    # El `+ 1` deja sitio a la propia oferta, que la búsqueda puede devolver.
    found = memory.similar(
        posting,
        states=MARKED_STATES,
        limit=MAX_SIMILAR + 1,
        threshold=SIMILARITY_THRESHOLD,
    )
    kept = [
        offer
        for offer in found
        if offer.job_id != posting.job_id
        and offer.state in MARKED_STATES
        and offer.score >= SIMILARITY_THRESHOLD
    ]
    kept.sort(key=lambda offer: offer.score, reverse=True)
    return tuple(kept[:MAX_SIMILAR])
