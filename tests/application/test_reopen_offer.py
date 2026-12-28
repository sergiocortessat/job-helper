from datetime import datetime

from job_helper.application.offer_results import RelatedOffer
from job_helper.application.reopen_offer import reopen_offer
from job_helper.domain.models import OfferRecord, OfferState
from job_helper.shared.errors import SemanticMemoryError

SEEN_AT = datetime(2026, 12, 1, 9, 0)


class InMemoryOfferStore:
    """Almacén falso: guarda `OfferRecord` en un dict y cuenta las llamadas."""

    def __init__(self, records: list[OfferRecord] | None = None):
        self.records = {record.job_id: record for record in records or []}
        self.calls: list[str] = []

    def record(self, job_id, *, score, excluded_rule, seen_at, title=None, company=None, url=None):
        self.calls.append("record")

    def is_seen(self, job_id: str) -> bool:
        return job_id in self.records

    def get(self, job_id: str) -> OfferRecord | None:
        return self.records.get(job_id)

    def mark(self, job_id: str, state: OfferState, marked_at: datetime) -> OfferRecord:
        self.calls.append("mark")
        existing = self.records.get(job_id)
        if existing is None:
            record = OfferRecord(
                job_id=job_id, state=state, first_seen=marked_at, marked_at=marked_at
            )
        else:
            record = existing.model_copy(update={"state": state, "marked_at": marked_at})
        self.records[job_id] = record
        return record

    def reopen(self, job_id: str) -> bool:
        self.calls.append("reopen")
        return self.records.pop(job_id, None) is not None

    def list_offers(self, state: OfferState | None = None) -> list[OfferRecord]:
        self.calls.append("list_offers")
        found = [r for r in self.records.values() if state is None or r.state == state]
        return sorted(found, key=lambda r: r.marked_at or r.first_seen, reverse=True)


class _NullMemory:
    """Memoria falsa mínima: no guarda nada."""

    def add(self, posting, state, saved_at) -> None:
        pass

    def similar(self, posting, *, states, limit: int, threshold: float) -> list[RelatedOffer]:
        return []

    def similar_to(self, job_id: str, *, limit: int) -> list[RelatedOffer] | None:
        return None

    def set_state(self, job_id: str, state: OfferState) -> bool:
        return True

    def remove(self, job_id: str) -> bool:
        return True

    def close(self) -> None:
        pass


MEMORY = _NullMemory()


class _RecordingMemory:
    """Memoria falsa: guarda `job_id -> estado`, anota las llamadas y puede fallar."""

    def __init__(self, states: dict[str, str] | None = None, *, fail: bool = False):
        self.states = dict(states or {})
        self.fail = fail
        self.calls: list[tuple[str, str]] = []

    def add(self, posting, state, saved_at) -> None:
        pass

    def similar(self, posting, *, states, limit: int, threshold: float) -> list[RelatedOffer]:
        return []

    def similar_to(self, job_id: str, *, limit: int) -> list[RelatedOffer] | None:
        return None

    def set_state(self, job_id: str, state: OfferState) -> bool:
        self.calls.append(("set_state", job_id))
        if self.fail:
            raise SemanticMemoryError("qdrant bloqueado")
        if job_id not in self.states:
            return False
        self.states[job_id] = state
        return True

    def remove(self, job_id: str) -> bool:
        self.calls.append(("remove", job_id))
        if self.fail:
            raise SemanticMemoryError("qdrant bloqueado")
        return self.states.pop(job_id, None) is not None

    def close(self) -> None:
        pass


def _scored(job_id: str, *, first_seen: datetime = SEEN_AT) -> OfferRecord:
    return OfferRecord(
        job_id=job_id,
        state="scored",
        first_seen=first_seen,
        score=7.5,
        title="Backend Engineer",
        company="Acme",
        url="https://example.com/1",
    )


def test_reopen_offer():
    store = InMemoryOfferStore([_scored("4012345678")])

    assert reopen_offer(store, MEMORY, job_id="4012345678").removed is True

    assert store.get("4012345678") is None
    assert store.is_seen("4012345678") is False


def test_reopen_offer_missing_returns_false():
    store = InMemoryOfferStore([_scored("1")])

    assert reopen_offer(store, MEMORY, job_id="999").removed is False
    assert list(store.records) == ["1"]


def test_reopen_removes_from_memory():
    store = InMemoryOfferStore([_scored("4012345678")])
    memory = _RecordingMemory({"4012345678": "applied"})

    result = reopen_offer(store, memory, job_id="4012345678")

    assert result.removed is True
    assert result.memory_ok is True
    assert memory.states == {}
    assert store.get("4012345678") is None


def test_reopen_missing_in_memory_is_not_an_error():
    store = InMemoryOfferStore([_scored("4012345678")])
    memory = _RecordingMemory()

    result = reopen_offer(store, memory, job_id="4012345678")

    assert result.removed is True
    assert result.memory_ok is True
    assert memory.calls == [("remove", "4012345678")]


def test_reopen_memory_failure_keeps_store_change():
    store = InMemoryOfferStore([_scored("4012345678")])
    memory = _RecordingMemory(fail=True)

    result = reopen_offer(store, memory, job_id="4012345678")

    assert result.removed is True
    assert result.memory_ok is False
    assert store.get("4012345678") is None
