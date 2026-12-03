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
from job_helper.application.results import DailyResult, Discard, ScoreFailure
from job_helper.domain.criteria import Criteria, resolve_searches
from job_helper.domain.models import CompanySignals, JobPosting, RankedJob
from job_helper.shared.errors import InvalidScoreError, LimitReachedError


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
        result=None,
    )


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
        for resolved in resolve_searches(criteria):
            cards.extend(source.search(resolved))
        return {"cards": cards}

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
        for card in state["candidates"]:
            try:
                posting = source.open_job(card)
            except LimitReachedError as error:
                limits = _with_limit(limits, error)
                break
            discard = full_exclusion(posting, criteria, store, run_at)
            if discard is None:
                opened.append(posting)
            else:
                discards.append(discard)
        return {"opened": opened, "discards": discards, "limits_reached": limits}

    def company(state: DailyState) -> dict[str, Any]:
        signals: dict[str, CompanySignals] = {}
        limits = list(state["limits_reached"])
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
        return {"signals": signals, "limits_reached": limits}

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
