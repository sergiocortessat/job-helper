"""Puertos de la aplicación: interfaces que implementa la infraestructura."""

from datetime import datetime
from typing import Protocol


class SeenStore(Protocol):
    """Almacén de ofertas ya vistas."""

    def is_seen(self, job_id: str) -> bool:
        """Indica si la oferta ya se registró."""
        ...

    def record(
        self,
        job_id: str,
        *,
        score: float | None,
        excluded_rule: str | None,
        seen_at: datetime,
    ) -> None:
        """Registra la oferta con su puntuación o la regla que la excluyó."""
        ...
