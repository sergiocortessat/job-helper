"""Puertos de la aplicación: interfaces que implementa la infraestructura."""

from datetime import datetime
from typing import Protocol

from job_helper.application.results import DailyResult, SearchResult
from job_helper.domain.criteria import Criteria, ResolvedSearch
from job_helper.domain.models import CompanySignals, JobPosting, SubScores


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

    def search(self, search: ResolvedSearch) -> SearchResult:
        """Devuelve las tarjetas (hasta `limits.max_cards_per_search`) y los avisos."""
        ...

    def open_job(self, posting: JobPosting) -> JobPosting:
        """Completa la oferta con su detalle. Cuenta contra `limits.max_jobs_opened`."""
        ...

    def company_signals(self, posting: JobPosting) -> CompanySignals:
        """Lee la página de la empresa. Cuenta contra `limits.max_company_pages`."""
        ...


class Scorer(Protocol):
    """Puntúa una oferta con un modelo."""

    def score(
        self,
        posting: JobPosting,
        signals: CompanySignals,
        profile: str,
        criteria: Criteria,
    ) -> SubScores:
        """Devuelve las notas de la oferta."""
        ...


class ShortlistWriter(Protocol):
    """Guarda el resultado del día."""

    def write(self, result: DailyResult) -> None:
        """Escribe el resultado; la fecha y la hora salen de `result.run_at`."""
        ...
