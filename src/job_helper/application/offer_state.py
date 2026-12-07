"""Casos de uso sobre el estado de las ofertas."""

import re
from datetime import datetime
from urllib.parse import parse_qsl, urlsplit

from job_helper.application.ports import OfferStateStore
from job_helper.domain.models import OfferRecord, OfferState
from job_helper.shared.errors import InvalidJobRefError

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


def mark_offer(store: OfferStateStore, ref: str, state: OfferState, at: datetime) -> OfferRecord:
    """Marca la oferta con un estado y la hora; si no estaba en el almacén, la crea."""
    return store.mark(parse_job_ref(ref), state, at)


def reopen_offer(store: OfferStateStore, ref: str) -> bool:
    """Borra la oferta del almacén para que se abra y puntúe de nuevo.

    Devuelve `False` si no estaba.
    """
    return store.reopen(parse_job_ref(ref))


def list_offers(store: OfferStateStore, state: OfferState | None = None) -> list[OfferRecord]:
    """Ofertas del almacén, filtradas por estado si se da, la más reciente primero."""
    return store.list_offers(state)
