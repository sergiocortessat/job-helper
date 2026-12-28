from datetime import datetime

from job_helper.application import find_similar_offers as find_similar_offers_module
from job_helper.application import list_offers as list_offers_module
from job_helper.application import mark_offer as mark_offer_module
from job_helper.application import reopen_offer as reopen_offer_module
from job_helper.application.mark_offer import mark_offer
from job_helper.application.offer_results import RelatedOffer, to_summary
from job_helper.application.ports import OfferStateStore
from job_helper.domain.models import OfferRecord, OfferState
from job_helper.shared.errors import SemanticMemoryError

SEEN_AT = datetime(2026, 12, 1, 9, 0)
MARKED_AT = datetime(2026, 12, 5, 18, 30)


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


def test_in_memory_store_satisfies_the_port():
    store: OfferStateStore = InMemoryOfferStore()

    assert store.get("1") is None


def test_mark_offer_existing():
    store = InMemoryOfferStore([_scored("4012345678")])

    result = mark_offer(store, MEMORY, job_id="4012345678", state="applied", at=MARKED_AT).record

    assert result.state == "applied"
    assert result.marked_at == MARKED_AT
    assert result.first_seen == SEEN_AT
    assert result.score == 7.5
    assert result.title == "Backend Engineer"
    assert result.company == "Acme"
    assert result.url == "https://example.com/1"
    assert to_summary(store.get("4012345678")) == result


def test_mark_offer_rejected_over_applied():
    store = InMemoryOfferStore([_scored("4012345678")])
    mark_offer(store, MEMORY, job_id="4012345678", state="applied", at=MARKED_AT)

    result = mark_offer(
        store, MEMORY, job_id="4012345678", state="rejected", at=datetime(2026, 12, 6, 8, 0)
    ).record

    assert result.state == "rejected"
    assert result.marked_at == datetime(2026, 12, 6, 8, 0)
    assert result.first_seen == SEEN_AT


def test_mark_offer_creates_missing():
    store = InMemoryOfferStore()

    result = mark_offer(store, MEMORY, job_id="4012345678", state="applied", at=MARKED_AT).record

    assert result.job_id == "4012345678"
    assert result.state == "applied"
    assert result.first_seen == MARKED_AT
    assert result.marked_at == MARKED_AT
    assert result.score is None
    assert result.title is None
    assert to_summary(store.get("4012345678")) == result


def test_mark_updates_memory_state():
    store = InMemoryOfferStore([_scored("4012345678")])
    memory = _RecordingMemory({"4012345678": "scored"})

    result = mark_offer(store, memory, job_id="4012345678", state="applied", at=MARKED_AT)

    assert result.memory == "updated"
    assert memory.states == {"4012345678": "applied"}
    assert result.record.state == "applied"


def test_mark_missing_in_memory():
    store = InMemoryOfferStore([_scored("4012345678")])
    memory = _RecordingMemory()

    result = mark_offer(store, memory, job_id="4012345678", state="rejected", at=MARKED_AT)

    assert result.memory == "missing"
    assert result.record.state == "rejected"
    assert store.get("4012345678").state == "rejected"
    assert memory.states == {}


def test_mark_memory_failure_keeps_store_change():
    store = InMemoryOfferStore([_scored("4012345678")])
    memory = _RecordingMemory(fail=True)

    result = mark_offer(store, memory, job_id="4012345678", state="applied", at=MARKED_AT)

    assert result.memory == "unavailable"
    assert result.record.state == "applied"
    assert store.get("4012345678").state == "applied"
    assert store.calls == ["mark"]


def test_offer_state_does_not_define_job_ref_helpers():
    for module in (
        mark_offer_module,
        reopen_offer_module,
        list_offers_module,
        find_similar_offers_module,
    ):
        assert not hasattr(module, "parse_job_ref")
        assert not hasattr(module, "offer_url")
