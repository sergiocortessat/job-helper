"""Filtros de candidatas del día: vistas, repetidas y exclusiones."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from job_helper.application.daily_result import Discard
from job_helper.application.ports import SeenStore
from job_helper.domain.criteria import Criteria
from job_helper.domain.exclusions import find_exclusion
from job_helper.domain.models import JobPosting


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
    *,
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
    posting: JobPosting, *, criteria: Criteria, store: SeenStore, run_at: datetime
) -> Discard | None:
    """Aplica la exclusión a una oferta abierta y registra el descarte, si lo hay."""
    return _exclude(posting, criteria, store, run_at, "full")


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
