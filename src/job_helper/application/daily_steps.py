"""Reglas del día como funciones puras: el histórico y la hora entran por parámetro."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from job_helper.application.daily_result import (
    CardOrigin,
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
    ShortlistEntry,
    TopPosition,
)
from job_helper.application.offer_results import RelatedOffer
from job_helper.application.ports import SeenStore, SemanticMemory
from job_helper.application.run_record import RunRecord
from job_helper.domain.criteria import Criteria
from job_helper.domain.exclusions import find_exclusion
from job_helper.domain.models import SCORE_NAMES, JobPosting, OfferState, RankedJob, SubScores
from job_helper.domain.rubric import rank, weighted_total

SIMILARITY_THRESHOLD = 0.8
MAX_SIMILAR = 3
MARKED_STATES: tuple[OfferState, ...] = ("applied", "rejected")


@dataclass(frozen=True)
class NewCards:
    """Tarjetas que quedan tras quitar las vistas y las repetidas."""

    kept: tuple[JobPosting, ...]
    already_seen: int
    duplicates: int


def new_cards(cards: Sequence[JobPosting], store: SeenStore) -> NewCards:
    """Quita las tarjetas ya vistas y las repetidas en la ejecución (se queda la primera)."""
    kept: list[JobPosting] = []
    in_run: set[str] = set()
    already_seen = 0
    duplicates = 0
    for card in cards:
        if store.is_seen(card.job_id):
            already_seen += 1
        elif card.job_id in in_run:
            duplicates += 1
        else:
            in_run.add(card.job_id)
            kept.append(card)
    return NewCards(tuple(kept), already_seen, duplicates)


def card_exclusion(
    cards: Sequence[JobPosting],
    criteria: Criteria,
    store: SeenStore,
    run_at: datetime,
) -> tuple[list[JobPosting], list[Discard]]:
    """Aplica la exclusión a tarjetas sin abrir y registra cada descarte."""
    candidates: list[JobPosting] = []
    discards: list[Discard] = []
    for card in cards:
        discard = _exclude(card, criteria, store, run_at, "card")
        if discard is None:
            candidates.append(card)
        else:
            discards.append(discard)
    return candidates, discards


def full_exclusion(
    posting: JobPosting, criteria: Criteria, store: SeenStore, run_at: datetime
) -> Discard | None:
    """Aplica la exclusión a una oferta abierta y registra el descarte, si lo hay."""
    return _exclude(posting, criteria, store, run_at, "full")


def to_ranked(
    posting: JobPosting,
    subscores: SubScores,
    criteria: Criteria,
    store: SeenStore,
    run_at: datetime,
) -> RankedJob:
    """Calcula el total ponderado y registra la oferta con su puntuación."""
    total = weighted_total(subscores, criteria.rubric.weights)
    store.record(
        posting.job_id,
        score=total,
        excluded_rule=None,
        seen_at=run_at,
        title=posting.title,
        company=posting.company,
        url=posting.url,
    )
    return RankedJob(posting=posting, total=total, subscores=subscores)


def similar_marked_offers(posting: JobPosting, memory: SemanticMemory) -> tuple[RelatedOffer, ...]:
    """Hasta `MAX_SIMILAR` ofertas aplicadas o rechazadas con similitud de `SIMILARITY_THRESHOLD`
    o más, la más parecida primero. Una oferta no es parecida a sí misma."""
    # El `+ 1` deja sitio a la propia oferta, que la búsqueda puede devolver.
    found = memory.similar(
        posting,
        states=MARKED_STATES,
        limit=MAX_SIMILAR + 1,
        threshold=SIMILARITY_THRESHOLD,
    )
    kept = [
        offer
        for offer in found
        if offer.job_id != posting.job_id
        and offer.state in MARKED_STATES
        and offer.score >= SIMILARITY_THRESHOLD
    ]
    kept.sort(key=lambda offer: offer.score, reverse=True)
    return tuple(kept[:MAX_SIMILAR])


def finish(
    ranked: Sequence[RankedJob],
    *,
    criteria: Criteria,
    run_at: datetime,
    discards: Sequence[Discard],
    opened: int,
    already_seen: int,
    duplicates: int,
    limits_reached: Sequence[str],
    score_errors: Sequence[ScoreFailure],
    warnings: Sequence[RunWarning],
    origins: Mapping[str, CardOrigin],
    unopened_by_limit: int,
    similar: Mapping[str, Sequence[RelatedOffer]] | None = None,
) -> DailyResult:
    """Aplica el ranking y construye el resultado del día."""
    top = tuple(
        _entry(job, origins[job.posting.job_id], (similar or {}).get(job.posting.job_id, ()))
        for job in rank(ranked, criteria.thresholds)
    )
    return DailyResult(
        run_at=run_at,
        min_score=criteria.thresholds.min_score,
        top=top,
        discards=tuple(discards),
        opened=opened,
        already_seen=already_seen,
        duplicates=duplicates,
        limits_reached=tuple(limits_reached),
        score_errors=tuple(score_errors),
        warnings=tuple(warnings),
        unopened_by_limit=unopened_by_limit,
    )


def build_run_record(
    *,
    started_at: datetime,
    finished_at: datetime,
    pages: Sequence[str],
    limits: Mapping[str, int],
    outcome: Literal["completed", "blocked", "error"],
    signal: str | None,
    error_code: str | None,
    result: DailyResult | None,
) -> RunRecord:
    """Construye el registro de la ejecución; sin `result` no hay top ni candidatas medidas."""
    top = (
        tuple(TopPosition(entry.job_id, entry.position, entry.search) for entry in result.top)
        if result is not None
        else ()
    )
    return RunRecord(
        started_at=started_at,
        finished_at=finished_at,
        pages=tuple(pages),
        limits=dict(limits),
        limits_reached=result.limits_reached if result is not None else (),
        signal=signal,
        outcome=outcome,
        error_code=error_code,
        unopened_by_limit=result.unopened_by_limit if result is not None else None,
        top=top,
    )


def _exclude(
    posting: JobPosting,
    criteria: Criteria,
    store: SeenStore,
    run_at: datetime,
    phase: Literal["card", "full"],
) -> Discard | None:
    exclusion = find_exclusion(posting, criteria)
    if exclusion is None:
        return None
    store.record(
        posting.job_id,
        score=None,
        excluded_rule=exclusion.rule,
        seen_at=run_at,
        title=posting.title,
        company=posting.company,
        url=posting.url,
    )
    return Discard(
        job_id=posting.job_id,
        title=posting.title,
        company=posting.company,
        phase=phase,
        rule=exclusion.rule,
        matched=exclusion.matched,
    )


def _entry(
    job: RankedJob, origin: CardOrigin, similar: Sequence[RelatedOffer] = ()
) -> ShortlistEntry:
    return ShortlistEntry(
        job_id=job.posting.job_id,
        title=job.posting.title,
        company=job.posting.company,
        url=job.posting.url,
        total=job.total,
        scores={name: getattr(job.subscores, name) for name in SCORE_NAMES},
        reasons=dict(job.subscores.reasons),
        uncited=tuple(job.subscores.uncited),
        position=origin.position,
        search=origin.search,
        similar=tuple(similar),
    )
