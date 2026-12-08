"""Resultados de las operaciones sobre las ofertas guardadas."""

from dataclasses import dataclass
from datetime import datetime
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
class OfferSummary:
    """Una oferta del almacén de estados tal como la ve la presentación.

    Lleva los mismos campos que `OfferRecord`.
    """

    job_id: str
    state: OfferState
    first_seen: datetime
    marked_at: datetime | None = None
    score: float | None = None
    excluded_rule: str | None = None
    title: str | None = None
    company: str | None = None
    url: str | None = None


def to_summary(record: OfferRecord) -> OfferSummary:
    """Copia un `OfferRecord` del almacén a un `OfferSummary`."""
    return OfferSummary(
        job_id=record.job_id,
        state=record.state,
        first_seen=record.first_seen,
        marked_at=record.marked_at,
        score=record.score,
        excluded_rule=record.excluded_rule,
        title=record.title,
        company=record.company,
        url=record.url,
    )


@dataclass(frozen=True)
class MarkResult:
    """Resultado de `mark applied|rejected`: el registro y qué pasó con la memoria."""

    record: OfferSummary
    memory: Literal["updated", "missing", "unavailable"]


@dataclass(frozen=True)
class ReopenResult:
    """Resultado de `mark reopen`: la oferta, si estaba en el almacén y si la memoria quedó al día.

    `job_id` es el id de la oferta que salió de la referencia.
    """

    job_id: str
    removed: bool
    memory_ok: bool
