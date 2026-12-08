"""Resultados de las operaciones sobre las ofertas guardadas."""

from dataclasses import dataclass
from typing import Literal

from job_helper.domain.models import OfferRecord, OfferState


@dataclass(frozen=True)
class RelatedOffer:
    """Una oferta guardada en la memoria, de cualquier estado, y su parecido con otra."""

    job_id: str
    title: str
    company: str
    state: OfferState
    score: float


@dataclass(frozen=True)
class SimilarOffersResult:
    """Resultado de buscar las ofertas parecidas a una guardada.

    `offers` es `None` si la oferta no está en la memoria. `threshold` es el umbral de
    «Parecida a», que esta búsqueda no aplica.
    """

    job_id: str
    offers: tuple[RelatedOffer, ...] | None
    threshold: float


@dataclass(frozen=True)
class MarkResult:
    """Resultado de `mark applied|rejected`: el registro y qué pasó con la memoria."""

    record: OfferRecord
    memory: Literal["updated", "missing", "unavailable"]


@dataclass(frozen=True)
class ReopenResult:
    """Resultado de `mark reopen`: la oferta, si estaba en el almacén y si la memoria quedó al día.

    `job_id` es el id de la oferta que salió de la referencia.
    """

    job_id: str
    removed: bool
    memory_ok: bool
