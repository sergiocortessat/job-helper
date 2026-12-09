"""Caso de uso: listar las ofertas del almacén."""

from job_helper.application.offer_results import OfferSummary, to_summary
from job_helper.application.ports import OfferStateStore
from job_helper.domain.models import OfferState


def list_offers(store: OfferStateStore, state: OfferState | None = None) -> list[OfferSummary]:
    """Ofertas del almacén, filtradas por estado si se da, la más reciente primero."""
    return [to_summary(record) for record in store.list_offers(state)]
