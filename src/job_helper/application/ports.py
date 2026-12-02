"""Puertos de la aplicación: interfaces que implementa la infraestructura."""

from datetime import datetime
from typing import Protocol

from job_helper.domain.criteria import ResolvedSearch
from job_helper.domain.models import CompanySignals, JobPosting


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


class JobSource(Protocol):
    """Fuente de ofertas de empleo."""

    def search(self, search: ResolvedSearch) -> list[JobPosting]:
        """Devuelve las tarjetas de la búsqueda, hasta `limits.max_cards_per_search`."""
        ...

    def open_job(self, posting: JobPosting) -> JobPosting:
        """Completa la oferta con su detalle. Cuenta contra `limits.max_jobs_opened`."""
        ...

    def company_signals(self, posting: JobPosting) -> CompanySignals:
        """Lee la página de la empresa. Cuenta contra `limits.max_company_pages`."""
        ...
