"""Tests de `infrastructure/linkedin/source.py` con página, locator y pacer falsos."""

import inspect
from typing import Any

import pytest
from playwright.sync_api import Error as PlaywrightError

from job_helper.application import RunWarning, SearchResult
from job_helper.application.ports import JobSource
from job_helper.domain.criteria import IntRange, Limits, LongPause, Pacing, ResolvedSearch
from job_helper.domain.models import CompanySignals, JobPosting
from job_helper.infrastructure.linkedin.pacing import HumanPacer
from job_helper.infrastructure.linkedin.selectors import (
    CARDS_SCRIPT,
    COMPANY_SCRIPT,
    DETAIL_SCRIPT,
    KEYWORDS_BOX,
)
from job_helper.infrastructure.linkedin.source import LinkedInJobSource
from job_helper.infrastructure.linkedin.urls import RESULTS_URL
from job_helper.shared.errors import (
    LimitReachedError,
    LoginRequiredError,
    PageStructureError,
    RunBlockedError,
)

RESULTS = "https://www.linkedin.com/jobs/search-results/?origin=JOBS_HOME_SEARCH_BUTTON"
LOGIN = "https://www.linkedin.com/authwall?trk=x"


class FakeLocator:
    def __init__(self, name: str, events: list[tuple[Any, ...]]) -> None:
        self._name = name
        self._events = events

    def click(self) -> None:
        self._events.append(("click", self._name))

    def fill(self, text: str) -> None:
        self._events.append(("fill", self._name, text))

    def press(self, key: str) -> None:
        self._events.append(("press", self._name, key))

    def press_sequentially(self, text: str) -> None:
        self._events.append(("type", self._name, text))


class FakePage:
    def __init__(
        self,
        events: list[tuple[Any, ...]],
        cards: list[dict[str, Any]] | None = None,
        login_after_goto: bool = False,
        results_timeout: bool = False,
        title: str = "",
        title_after_goto: str | None = None,
        url_after_goto: str | None = None,
        title_after_wait: str | None = None,
    ) -> None:
        self._events = events
        self.url = "about:blank"
        self.cards = cards or []
        self.login_after_goto = login_after_goto
        self.results_timeout = results_timeout
        self.page_title = title
        self.title_after_goto = title_after_goto
        self.url_after_goto = url_after_goto
        self.title_after_wait = title_after_wait

    def goto(self, url: str) -> None:
        self._events.append(("goto", url))
        self.url = LOGIN if self.login_after_goto else (self.url_after_goto or url)
        if self.title_after_goto is not None:
            self.page_title = self.title_after_goto

    def title(self) -> str:
        return self.page_title

    def locator(self, selector: str) -> FakeLocator:
        return FakeLocator(selector, self._events)

    def wait_for_url(self, pattern: Any) -> None:
        self._events.append(("wait_for_url", pattern))
        if self.title_after_wait is not None:
            self.page_title = self.title_after_wait
        if self.results_timeout:
            raise PlaywrightError("timeout")
        self.url = RESULTS

    def evaluate(self, script: str) -> Any:
        self._events.append(("evaluate", script))
        if script == CARDS_SCRIPT:
            return self.cards
        if script == DETAIL_SCRIPT:
            return {"description": "Texto", "criteria": {}, "flags": []}
        if script == COMPANY_SCRIPT:
            return {"labels": ["Verified", "Founded 2010"]}
        raise AssertionError(script)


def _pacer(events: list[tuple[Any, ...]]) -> HumanPacer:
    pacing = Pacing(
        typing_ms_per_char=IntRange(min=50, max=150),
        between_actions_s=IntRange(min=2, max=5),
        long_pause=LongPause(every_n_opens=100, seconds=IntRange(min=30, max=60)),
    )

    class Rng:
        def uniform(self, a: float, b: float) -> float:
            return b

    return HumanPacer(pacing, Rng(), lambda s: events.append(("sleep", s)))


def _limits(cards: int = 25, opened: int = 10, companies: int = 10) -> Limits:
    return Limits(
        max_searches=5,
        max_cards_per_search=cards,
        max_jobs_opened=opened,
        max_company_pages=companies,
    )


def _card(n: int) -> dict[str, Any]:
    return {
        "job_id": str(n),
        "title": f"Dev {n}",
        "company": "Acme",
        "company_url": "https://www.linkedin.com/company/acme/",
        "location": "Madrid",
        "workplace": None,
        "flags": [],
    }


def _posting(company_url: str | None = "https://www.linkedin.com/company/acme/") -> JobPosting:
    return JobPosting(
        job_id="42",
        title="Dev",
        company="Acme",
        location="Madrid",
        workplace="remote",
        is_repost=False,
        url="https://www.linkedin.com/jobs/view/42/",
        company_url=company_url,
    )


def _source(
    page: FakePage, events: list[tuple[Any, ...]], limits: Limits | None = None
) -> LinkedInJobSource:
    return LinkedInJobSource(page, _pacer(events), limits or _limits())  # type: ignore[arg-type]


def _gotos(events: list[tuple[Any, ...]]) -> list[str]:
    return [e[1] for e in events if e[0] == "goto"]


def _search(workplace: tuple[str, ...] = ()) -> ResolvedSearch:
    return ResolvedSearch(keywords="py", location="España", geo_id=105646813, workplace=workplace)


def test_search_types_then_filters_by_geo_id() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events, cards=[_card(1)]), events)

    result = source.search(_search(("remote", "hybrid")))

    assert [p.job_id for p in result.cards] == ["1"]
    kinds = [e[0] for e in events]
    # Orden: escribir -> pausa -> Enter -> esperar resultados -> URL con el texto y geoId
    first_type = kinds.index("type")
    enter = events.index(("press", KEYWORDS_BOX, "Enter"))
    wait = events.index(("wait_for_url", RESULTS_URL))
    last_goto = max(i for i, e in enumerate(events) if e[0] == "goto")
    assert first_type < enter < wait < last_goto
    assert kinds[first_type:enter].count("sleep") >= 1
    assert events[last_goto][1] == (
        "https://www.linkedin.com/jobs/search-results/?origin=JOBS_HOME_SEARCH_BUTTON"
        "&keywords=py%20remote%20or%20hybrid&geoId=105646813"
    )
    assert events.index(("evaluate", CARDS_SCRIPT)) > last_goto
    # Letra a letra, con las modalidades escritas en el texto
    typed = "".join(e[2] for e in events if e[:2] == ("type", KEYWORDS_BOX))
    assert typed == "py remote or hybrid"
    assert all(len(e[2]) == 1 for e in events if e[0] == "type")


def test_search_reloads_results_url_with_f_tpr() -> None:
    with_filter: list[tuple[Any, ...]] = []
    without_filter: list[tuple[Any, ...]] = []
    search = _search(("remote",))

    _source(FakePage(with_filter, cards=[_card(1)]), with_filter).search(
        search.model_copy(update={"posted_within_days": 3})
    )
    _source(FakePage(without_filter, cards=[_card(1)]), without_filter).search(search)

    reloaded = _gotos(with_filter)[-1]
    assert "f_TPR=r259200" in reloaded.split("?", 1)[1].split("&")
    assert "keywords=py%20remote" in reloaded
    assert "geoId=105646813" in reloaded
    assert "f_TPR" not in _gotos(without_filter)[-1]
    # La secuencia de acciones es la misma con y sin filtro.
    assert [e[0] for e in with_filter] == [e[0] for e in without_filter]


def test_search_clears_keywords_box_before_typing() -> None:
    """La caja se vacía antes de escribir, por si LinkedIn la trae rellena."""
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events), events)
    source.search(_search())
    clear = events.index(("fill", KEYWORDS_BOX, ""))
    first_type = next(i for i, e in enumerate(events) if e[:2] == ("type", KEYWORDS_BOX))
    assert events.index(("click", KEYWORDS_BOX)) < clear < first_type


def test_search_results_timeout_is_page_structure_error() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events, results_timeout=True), events)
    with pytest.raises(PageStructureError):
        source.search(_search())


def test_search_caps_cards() -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, cards=[_card(n) for n in range(1, 8)])
    source = _source(page, events, _limits(cards=3))

    result = source.search(_search())

    assert [p.job_id for p in result.cards] == ["1", "2", "3"]


def test_search_skips_broken_card() -> None:
    events: list[tuple[Any, ...]] = []
    broken = {**_card(2), "title": None}
    source = _source(FakePage(events, cards=[_card(1), broken, _card(3)]), events)

    result = source.search(_search())

    assert [p.job_id for p in result.cards] == ["1", "3"]
    assert result.skipped == (RunWarning("skipped_card", "py", ("title",)),)


def test_search_all_cards_broken_raises_page_structure() -> None:
    events: list[tuple[Any, ...]] = []
    cards = [{**_card(1), "title": None}, {**_card(2), "company": None}]
    source = _source(FakePage(events, cards=cards), events)

    with pytest.raises(PageStructureError) as raised:
        source.search(_search())

    assert {d.field for d in raised.value.details} == {"title", "company"}


def test_search_without_cards_returns_empty_result_without_warning() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events, cards=[]), events)

    assert source.search(_search()) == SearchResult(cards=(), positions=(), skipped=())


def test_open_job_limit() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events), events, _limits(opened=2))

    for _ in range(2):
        opened = source.open_job(_posting())
        assert opened.description == "Texto"
    gotos_before = len(_gotos(events))

    with pytest.raises(LimitReachedError):
        source.open_job(_posting())

    assert len(_gotos(events)) == gotos_before
    assert source.jobs_opened == 2


def test_company_signals_limit() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events), events, _limits(companies=2))

    # Sin company_url: señales vacías, sin navegar ni contar
    assert source.company_signals(_posting(company_url=None)) == CompanySignals()
    assert _gotos(events) == []
    assert source.company_pages == 0

    for _ in range(2):
        assert source.company_signals(_posting()).verified is True
    gotos_before = len(_gotos(events))

    with pytest.raises(LimitReachedError):
        source.company_signals(_posting())

    assert len(_gotos(events)) == gotos_before
    assert _gotos(events)[0] == "https://www.linkedin.com/company/acme/about/"


@pytest.mark.parametrize("operation", ["search", "open_job", "company_signals"])
def test_login_wall_raises(operation: str) -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events, login_after_goto=True), events)

    with pytest.raises(LoginRequiredError):
        if operation == "search":
            source.search(_search())
        elif operation == "open_job":
            source.open_job(_posting())
        else:
            source.company_signals(_posting())


def _run(source: LinkedInJobSource, operation: str) -> None:
    if operation == "search":
        source.search(_search())
    elif operation == "open_job":
        source.open_job(_posting())
    else:
        source.company_signals(_posting())


@pytest.mark.parametrize("operation", ["search", "open_job", "company_signals"])
def test_risk_signal_stops_source(operation: str) -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, title_after_goto="Security Verification | LinkedIn")
    source = _source(page, events)

    with pytest.raises(RunBlockedError) as raised:
        _run(source, operation)

    assert raised.value.signal == "security_verification"
    last = max(i for i, e in enumerate(events) if e[0] == "goto")
    assert [e for e in events[last + 1 :] if e[0] in ("sleep", "goto")] == []
    assert len(source.visited_pages) >= 1


def test_risk_signal_by_url_stops_without_pause() -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, url_after_goto="https://www.linkedin.com/checkpoint/challenge/x?a=1")
    source = _source(page, events)

    with pytest.raises(RunBlockedError) as raised:
        source.open_job(_posting())

    assert raised.value.signal == "checkpoint"
    assert [e for e in events if e[0] == "sleep"] == []
    assert len(_gotos(events)) == 1


def test_risk_after_wait_for_url_stops_search() -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, title_after_wait="Please complete the CAPTCHA")
    source = _source(page, events)

    with pytest.raises(RunBlockedError) as raised:
        source.search(_search())

    assert raised.value.signal == "captcha"
    assert events[-1][0] == "wait_for_url"
    assert ("evaluate", CARDS_SCRIPT) not in events


def test_risk_in_wait_for_url_failure_branch_wins_over_structure_error() -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, results_timeout=True, title_after_wait="Unusual activity")
    source = _source(page, events)

    with pytest.raises(RunBlockedError) as raised:
        source.search(_search())

    assert raised.value.signal == "unusual_activity"


def test_login_url_raises_login_required() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events, login_after_goto=True, title="Sign in"), events)

    with pytest.raises(LoginRequiredError):
        source.open_job(_posting())

    assert [e for e in events if e[0] == "sleep"] == []


def test_risk_title_wins_over_login_url() -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, login_after_goto=True, title_after_goto="Account restricted")
    source = _source(page, events)

    with pytest.raises(RunBlockedError) as raised:
        source.open_job(_posting())

    assert raised.value.signal == "restricted"


def test_visited_pages_strip_query_and_keep_order() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events), events)

    source.open_job(_posting())
    source.company_signals(_posting())

    assert source.visited_pages == (
        "https://www.linkedin.com/jobs/view/42/",
        "https://www.linkedin.com/company/acme/about/",
    )
    assert isinstance(source.visited_pages, tuple)


def test_search_visited_pages_have_no_query() -> None:
    events: list[tuple[Any, ...]] = []
    source = _source(FakePage(events, cards=[_card(1)]), events)

    source.search(_search())

    assert source.visited_pages
    assert all("?" not in url and "keywords" not in url for url in source.visited_pages)


def test_search_returns_positions() -> None:
    events: list[tuple[Any, ...]] = []
    broken = {**_card(2), "title": None}
    source = _source(FakePage(events, cards=[_card(1), broken, _card(3)]), events)

    result = source.search(_search())

    assert [p.job_id for p in result.cards] == ["1", "3"]
    assert result.positions == (1, 3)


def test_search_positions_respect_card_cap() -> None:
    events: list[tuple[Any, ...]] = []
    page = FakePage(events, cards=[_card(n) for n in range(1, 8)])
    source = _source(page, events, _limits(cards=3))

    assert source.search(_search()).positions == (1, 2, 3)


def test_implements_job_source() -> None:
    for name in ("search", "open_job", "company_signals"):
        port = inspect.signature(getattr(JobSource, name))
        impl = inspect.signature(getattr(LinkedInJobSource, name))
        assert list(impl.parameters) == list(port.parameters)
    assert isinstance(LinkedInJobSource.visited_pages, property)
    assert isinstance(JobSource.visited_pages, property)
