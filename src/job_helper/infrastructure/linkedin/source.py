"""`LinkedInJobSource`: implementa `JobSource` sobre una pestaña ya conectada al Chrome."""

from typing import Any

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page

from job_helper.application import RunWarning, SearchResult
from job_helper.domain.criteria import Limits, ResolvedSearch
from job_helper.domain.models import CompanySignals, JobPosting
from job_helper.infrastructure.linkedin.pacing import HumanPacer
from job_helper.infrastructure.linkedin.parsing import parse_card, parse_company, parse_detail
from job_helper.infrastructure.linkedin.risk import detect_risk
from job_helper.infrastructure.linkedin.selectors import (
    CARDS_SCRIPT,
    COMPANY_SCRIPT,
    DETAIL_SCRIPT,
    KEYWORDS_BOX,
)
from job_helper.infrastructure.linkedin.urls import (
    JOBS_HOME,
    RESULTS_URL,
    company_about_url,
    is_login_wall,
    job_url,
    search_text,
    strip_query,
    with_search_filters,
)
from job_helper.shared.errors import (
    LimitReachedError,
    LoginRequiredError,
    PageStructureError,
    RunBlockedError,
)


class LinkedInJobSource:
    """Lee ofertas de LinkedIn con una pestaña ya abierta, sin login ni navegador propio.

    De la página solo usa `goto`, `url`, `title`, `locator`, `wait_for_url` y `evaluate`.
    Los límites se comprueban antes de navegar.
    """

    def __init__(self, page: Page, pacer: HumanPacer, limits: Limits) -> None:
        self._page = page
        self._pacer = pacer
        self._limits = limits
        self.jobs_opened = 0
        self.company_pages = 0
        self._visited: list[str] = []

    @property
    def visited_pages(self) -> tuple[str, ...]:
        """URLs visitadas en orden, sin query ni fragmento."""
        return tuple(self._visited)

    def _check_risk(self) -> None:
        url = self._page.url
        self._visited.append(strip_query(url))
        signal = detect_risk(url, self._page.title())
        if signal is not None:
            raise RunBlockedError(signal)
        if is_login_wall(url):
            raise LoginRequiredError()

    def _goto(self, url: str) -> None:
        self._page.goto(url)
        self._check_risk()
        self._pacer.pause()

    def _evaluate(self, script: str) -> Any:
        return self._page.evaluate(script)

    def search(self, search: ResolvedSearch) -> SearchResult:
        """Escribe la búsqueda con ritmo humano, filtra por ubicación y lee las tarjetas.

        La caja de LinkedIn recibe las palabras clave y las modalidades en un solo texto
        («Backend Python remote or hybrid»). Después se recargan los resultados con ese
        texto y el `geoId` en la URL, y con `posted_within_days` también el filtro de fecha
        (`f_TPR`): LinkedIn ignora la ubicación escrita y, tras Enter, no siempre deja el
        texto en la URL. El flujo de acciones es el mismo con y sin filtro.

        Una tarjeta sin campo obligatorio se salta con un aviso. Si todas las tarjetas
        leídas están rotas, falla con `PageStructureError`.
        """
        self._goto(JOBS_HOME)
        box = self._page.locator(KEYWORDS_BOX)
        box.click()
        box.fill("")
        text = search_text(search.keywords, search.workplace)
        self._pacer.type_text(box, text)
        self._pacer.pause()
        box.press("Enter")
        try:
            self._page.wait_for_url(RESULTS_URL)
        except PlaywrightError as error:
            self._check_risk()
            raise PageStructureError("resultados de búsqueda", ["results_url"]) from error
        self._check_risk()
        self._goto(
            with_search_filters(self._page.url, text, search.geo_id, search.posted_within_days)
        )
        raw_cards = self._evaluate(CARDS_SCRIPT) or []
        cards = raw_cards[: self._limits.max_cards_per_search]
        parsed: list[JobPosting] = []
        positions: list[int] = []
        skipped: list[RunWarning] = []
        for position, raw in enumerate(cards, start=1):
            try:
                parsed.append(parse_card(raw))
                positions.append(position)
            except PageStructureError as error:
                missing = tuple(detail.field for detail in error.details if detail.field)
                skipped.append(RunWarning("skipped_card", search.keywords, missing))
        if skipped and not parsed:
            fields = sorted({name for warning in skipped for name in warning.missing})
            raise PageStructureError("tarjeta de resultados", fields)
        return SearchResult(cards=tuple(parsed), positions=tuple(positions), skipped=tuple(skipped))

    def open_job(self, posting: JobPosting) -> JobPosting:
        """Abre la oferta y la completa con su detalle. Cuenta contra `max_jobs_opened`."""
        if self.jobs_opened >= self._limits.max_jobs_opened:
            raise LimitReachedError("limits.max_jobs_opened", self._limits.max_jobs_opened)
        self.jobs_opened += 1
        self._goto(job_url(posting.job_id))
        raw = self._evaluate(DETAIL_SCRIPT)
        self._pacer.after_open()
        return parse_detail(posting, raw or {})

    def company_signals(self, posting: JobPosting) -> CompanySignals:
        """Lee la página «About» de la empresa. Cuenta contra `max_company_pages`."""
        if posting.company_url is None:
            return CompanySignals()
        if self.company_pages >= self._limits.max_company_pages:
            raise LimitReachedError("limits.max_company_pages", self._limits.max_company_pages)
        self.company_pages += 1
        self._goto(company_about_url(posting.company_url))
        return parse_company(self._evaluate(COMPANY_SCRIPT))
