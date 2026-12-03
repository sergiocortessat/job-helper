"""Orquestación del día con un grafo de LangGraph; las reglas viven en `daily_steps`."""

from collections.abc import Callable
from datetime import datetime
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from job_helper.application.daily_steps import (
    card_exclusion,
    finish,
    full_exclusion,
    new_cards,
    to_ranked,
)
from job_helper.application.ports import JobSource, Scorer, SeenStore, ShortlistWriter
from job_helper.application.results import DailyResult, Discard, RunWarning, ScoreFailure
from job_helper.domain.criteria import Criteria, resolve_searches
from job_helper.domain.models import CompanySignals, JobPosting, RankedJob
from job_helper.shared.errors import InvalidScoreError, LimitReachedError, PageStructureError


class DailyState(TypedDict):
    """Estado que pasa de un nodo al siguiente."""

    cards: list[JobPosting]
    candidates: list[JobPosting]
    opened: list[JobPosting]
    signals: dict[str, CompanySignals]
    ranked: list[RankedJob]
    discards: list[Discard]
    already_seen: int
    duplicates: int
    limits_reached: list[str]
    score_errors: list[ScoreFailure]
    warnings: list[RunWarning]
    result: DailyResult | None


def _initial_state() -> DailyState:
    return DailyState(
        cards=[],
        candidates=[],
        opened=[],
        signals={},
        ranked=[],
        discards=[],
        already_seen=0,
        duplicates=0,
        limits_reached=[],
        score_errors=[],
        warnings=[],
        result=None,
    )


def _missing_fields(error: PageStructureError) -> tuple[str, ...]:
    return tuple(detail.field for detail in error.details if detail.field)


def _job_subject(posting: JobPosting) -> str:
    return f"{posting.title} ({posting.job_id})"


def _with_limit(limits: list[str], error: LimitReachedError) -> list[str]:
    return limits if error.limit in limits else [*limits, error.limit]


def build_daily_graph(
    *,
    source: JobSource,
    store: SeenStore,
    scorer: Scorer,
    writer: ShortlistWriter,
    criteria: Criteria,
    profile: str,
    run_at: datetime,
) -> Any:
    """Construye y compila el grafo del día con sus dependencias en el cierre de cada nodo."""

    def search(state: DailyState) -> dict[str, Any]:
        cards: list[JobPosting] = []
        warnings = list(state["warnings"])
        searches = 0
        for resolved in resolve_searches(criteria):
            searches += 1
            found = source.search(resolved)
            cards.extend(found.cards)
            warnings.extend(found.skipped)
            if not found.cards and not found.skipped:
                warnings.append(RunWarning("empty_search", resolved.keywords, ()))
        if searches and not cards:
            raise PageStructureError("resultados de búsqueda", ["cards"])
        return {"cards": cards, "warnings": warnings}

    def dedupe(state: DailyState) -> dict[str, Any]:
        fresh = new_cards(state["cards"], store)
        return {
            "cards": list(fresh.kept),
            "already_seen": fresh.already_seen,
            "duplicates": fresh.duplicates,
        }

    def card_filter(state: DailyState) -> dict[str, Any]:
        candidates, discards = card_exclusion(state["cards"], criteria, store, run_at)
        return {"candidates": candidates, "discards": [*state["discards"], *discards]}

    def open_jobs(state: DailyState) -> dict[str, Any]:
        opened: list[JobPosting] = []
        discards = list(state["discards"])
        limits = list(state["limits_reached"])
        warnings = list(state["warnings"])
        attempts = 0
        broken_fields: set[str] = set()
        broken = 0
        for card in state["candidates"]:
            try:
                posting = source.open_job(card)
            except LimitReachedError as error:
                limits = _with_limit(limits, error)
                break
            except PageStructureError as error:
                attempts += 1
                broken += 1
                missing = _missing_fields(error)
                broken_fields.update(missing)
                warnings.append(RunWarning("skipped_job", _job_subject(card), missing))
                continue
            attempts += 1
            discard = full_exclusion(posting, criteria, store, run_at)
            if discard is None:
                opened.append(posting)
            else:
                discards.append(discard)
        if attempts and broken == attempts:
            raise PageStructureError("detalle de la oferta", sorted(broken_fields))
        return {
            "opened": opened,
            "discards": discards,
            "limits_reached": limits,
            "warnings": warnings,
        }

    def company(state: DailyState) -> dict[str, Any]:
        signals: dict[str, CompanySignals] = {}
        limits = list(state["limits_reached"])
        warnings = list(state["warnings"])
        limit_hit = False
        for posting in state["opened"]:
            if limit_hit:
                signals[posting.job_id] = CompanySignals()
                continue
            try:
                signals[posting.job_id] = source.company_signals(posting)
            except LimitReachedError as error:
                limits = _with_limit(limits, error)
                limit_hit = True
                signals[posting.job_id] = CompanySignals()
            except PageStructureError as error:
                signals[posting.job_id] = CompanySignals()
                warnings.append(
                    RunWarning("company_unreadable", _job_subject(posting), _missing_fields(error))
                )
        return {"signals": signals, "limits_reached": limits, "warnings": warnings}

    def score(state: DailyState) -> dict[str, Any]:
        ranked: list[RankedJob] = []
        failures: list[ScoreFailure] = []
        for posting in state["opened"]:
            try:
                subscores = scorer.score(
                    posting, state["signals"][posting.job_id], profile, criteria
                )
            except InvalidScoreError as error:
                failures.append(ScoreFailure(posting.job_id, posting.title, error.code))
                continue
            ranked.append(to_ranked(posting, subscores, criteria, store, run_at))
        return {"ranked": ranked, "score_errors": failures}

    def write(state: DailyState) -> dict[str, Any]:
        result = finish(
            state["ranked"],
            criteria=criteria,
            run_at=run_at,
            discards=state["discards"],
            opened=len(state["opened"]),
            already_seen=state["already_seen"],
            duplicates=state["duplicates"],
            limits_reached=state["limits_reached"],
            score_errors=state["score_errors"],
            warnings=state["warnings"],
        )
        writer.write(result)
        return {"result": result}

    nodes: list[tuple[str, Callable[[DailyState], dict[str, Any]]]] = [
        ("search", search),
        ("dedupe", dedupe),
        ("card_filter", card_filter),
        ("open_jobs", open_jobs),
        ("company", company),
        ("score", score),
        ("write", write),
    ]
    graph = StateGraph(DailyState)
    for name, node in nodes:
        graph.add_node(name, node)
    graph.add_edge(START, nodes[0][0])
    for (current, _), (following, _) in zip(nodes, nodes[1:], strict=False):
        graph.add_edge(current, following)
    graph.add_edge(nodes[-1][0], END)
    return graph.compile()


def run_daily_graph(
    *,
    source: JobSource,
    store: SeenStore,
    scorer: Scorer,
    writer: ShortlistWriter,
    criteria: Criteria,
    profile: str,
    run_at: datetime,
) -> DailyResult:
    """Ejecuta el grafo con el estado inicial vacío y devuelve el resultado del día."""
    graph = build_daily_graph(
        source=source,
        store=store,
        scorer=scorer,
        writer=writer,
        criteria=criteria,
        profile=profile,
        run_at=run_at,
    )
    state = graph.invoke(_initial_state())
    result = state["result"]
    if result is None:
        raise RuntimeError("El grafo terminó sin resultado")
    return result
