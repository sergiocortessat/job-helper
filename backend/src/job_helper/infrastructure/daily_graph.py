"""Orquestación del día con un grafo de LangGraph; las reglas viven en `candidate_filters`,
`offer_scoring`, `marked_similarity`, `daily_outcome` y `run_record`."""

from collections.abc import Callable
from datetime import datetime
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from job_helper.application.candidate_filters import card_exclusion, full_exclusion, new_cards
from job_helper.application.daily_outcome import finish
from job_helper.application.daily_result import (
    CardOrigin,
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
)
from job_helper.application.marked_similarity import similar_marked_offers
from job_helper.application.offer_results import RelatedOffer
from job_helper.application.offer_scoring import to_ranked
from job_helper.application.ports import (
    JobSource,
    RunBlock,
    RunLog,
    Scorer,
    SeenStore,
    SemanticMemory,
    ShortlistWriter,
)
from job_helper.application.run_record import build_run_record
from job_helper.domain.criteria import Criteria, resolve_searches
from job_helper.domain.models import JobPosting, RankedJob
from job_helper.shared.errors import (
    InvalidScoreError,
    JobHelperError,
    LimitReachedError,
    PageStructureError,
    RunBlockedError,
    SemanticMemoryError,
)


class DailyState(TypedDict):
    """Estado que pasa de un nodo al siguiente."""

    cards: list[JobPosting]
    candidates: list[JobPosting]
    opened: list[JobPosting]
    ranked: list[RankedJob]
    discards: list[Discard]
    already_seen: int
    duplicates: int
    limits_reached: list[str]
    score_errors: list[ScoreFailure]
    warnings: list[RunWarning]
    origins: dict[str, CardOrigin]
    unopened: int
    similar: dict[str, tuple[RelatedOffer, ...]]
    result: DailyResult | None


def _initial_state() -> DailyState:
    return DailyState(
        cards=[],
        candidates=[],
        opened=[],
        ranked=[],
        discards=[],
        already_seen=0,
        duplicates=0,
        limits_reached=[],
        score_errors=[],
        warnings=[],
        origins={},
        unopened=0,
        similar={},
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
    memory: SemanticMemory | None = None,
) -> Any:
    """Construye y compila el grafo del día con sus dependencias en el cierre de cada nodo."""

    def search(state: DailyState) -> dict[str, Any]:
        cards: list[JobPosting] = []
        warnings = list(state["warnings"])
        origins: dict[str, CardOrigin] = {}
        searches = 0
        for resolved in resolve_searches(criteria):
            searches += 1
            found = source.search(resolved)
            cards.extend(found.cards)
            for card, position in zip(found.cards, found.positions, strict=True):
                origins.setdefault(card.job_id, CardOrigin(position, resolved.keywords))
            warnings.extend(found.skipped)
            if not found.cards and not found.skipped:
                warnings.append(RunWarning("empty_search", resolved.keywords, ()))
        if searches and not cards:
            raise PageStructureError("resultados de búsqueda", ["cards"])
        return {"cards": cards, "warnings": warnings, "origins": origins}

    def dedupe(state: DailyState) -> dict[str, Any]:
        fresh = new_cards(state["cards"], store)
        return {
            "cards": list(fresh.kept),
            "already_seen": fresh.already_seen,
            "duplicates": fresh.duplicates,
        }

    def card_filter(state: DailyState) -> dict[str, Any]:
        candidates, discards = card_exclusion(
            state["cards"], criteria=criteria, store=store, run_at=run_at
        )
        return {"candidates": candidates, "discards": [*state["discards"], *discards]}

    def open_jobs(state: DailyState) -> dict[str, Any]:
        opened: list[JobPosting] = []
        discards = list(state["discards"])
        limits = list(state["limits_reached"])
        warnings = list(state["warnings"])
        attempts = 0
        broken_fields: set[str] = set()
        broken = 0
        unopened = 0
        for index, card in enumerate(state["candidates"]):
            try:
                posting = source.open_job(card)
            except LimitReachedError as error:
                limits = _with_limit(limits, error)
                unopened = len(state["candidates"]) - index
                break
            except PageStructureError as error:
                attempts += 1
                broken += 1
                missing = _missing_fields(error)
                broken_fields.update(missing)
                warnings.append(RunWarning("skipped_job", _job_subject(card), missing))
                continue
            attempts += 1
            discard = full_exclusion(posting, criteria=criteria, store=store, run_at=run_at)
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
            "unopened": unopened,
        }

    def score(state: DailyState) -> dict[str, Any]:
        ranked: list[RankedJob] = []
        failures: list[ScoreFailure] = []
        warnings = list(state["warnings"])
        similar: dict[str, tuple[RelatedOffer, ...]] = {}
        active = memory
        for posting in state["opened"]:
            try:
                subscores = scorer.score(posting, profile, criteria)
            except InvalidScoreError as error:
                failures.append(ScoreFailure(posting.job_id, posting.title, error.code))
                continue
            ranked.append(
                to_ranked(posting, subscores, criteria=criteria, store=store, run_at=run_at)
            )
            if active is None:
                continue
            try:
                found = similar_marked_offers(posting, active)
                active.add(posting, "scored", run_at)
            except SemanticMemoryError as error:
                warnings.append(RunWarning("memory_unavailable", str(error.args[0]), ()))
                active = None
                continue
            if found:
                similar[posting.job_id] = found
        return {
            "ranked": ranked,
            "score_errors": failures,
            "warnings": warnings,
            "similar": similar,
        }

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
            origins=state["origins"],
            unopened_by_limit=state["unopened"],
            similar=state["similar"],
        )
        writer.write(result)
        return {"result": result}

    nodes: list[tuple[str, Callable[[DailyState], dict[str, Any]]]] = [
        ("search", search),
        ("dedupe", dedupe),
        ("card_filter", card_filter),
        ("open_jobs", open_jobs),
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
    run_log: RunLog,
    run_block: RunBlock,
    memory: SemanticMemory | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now().astimezone(),
) -> DailyResult:
    """Ejecuta el grafo, registra la ejecución y bloquea el día si salta una señal de riesgo.

    Solo `RunBlockedError` escribe el bloqueo; `LoginRequiredError` se registra como `error`.
    """
    graph = build_daily_graph(
        source=source,
        store=store,
        scorer=scorer,
        writer=writer,
        criteria=criteria,
        profile=profile,
        run_at=run_at,
        memory=memory,
    )
    limits = criteria.limits.model_dump()

    def record(
        outcome: Literal["completed", "blocked", "error"],
        signal: str | None,
        error_code: str | None,
        result: DailyResult | None,
    ) -> None:
        run_log.append(
            build_run_record(
                started_at=run_at,
                finished_at=clock(),
                pages=source.visited_pages,
                limits=limits,
                outcome=outcome,
                signal=signal,
                error_code=error_code,
                result=result,
            )
        )

    try:
        state = graph.invoke(_initial_state())
    except RunBlockedError as error:
        run_block.block(error.signal, clock())
        record("blocked", error.signal, error.code, None)
        raise
    except JobHelperError as error:
        record("error", None, error.code, None)
        raise
    except Exception:
        record("error", None, "UNEXPECTED", None)
        raise
    result = state["result"]
    if result is None:
        raise RuntimeError("El grafo terminó sin resultado")
    record("completed", None, None, result)
    return result
