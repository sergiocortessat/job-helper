from datetime import datetime

from job_helper.application.list_offers import list_offers
from job_helper.domain.models import OfferRecord, OfferState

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


def test_list_offers_without_filter_returns_all_most_recent_first():
    store = InMemoryOfferStore(
        [
            _scored("1", first_seen=datetime(2026, 12, 1)),
            _scored("2", first_seen=datetime(2026, 12, 3)),
            _scored("3", first_seen=datetime(2026, 12, 2)),
        ]
    )

    assert [r.job_id for r in list_offers(store)] == ["2", "3", "1"]


def test_list_offers_filters_by_state():
    store = InMemoryOfferStore(
        [
            _scored("1"),
            OfferRecord(job_id="2", state="discarded", first_seen=SEEN_AT, excluded_rule="r"),
            OfferRecord(job_id="3", state="applied", first_seen=SEEN_AT, marked_at=MARKED_AT),
        ]
    )

    assert [r.job_id for r in list_offers(store, "discarded")] == ["2"]
    assert [r.job_id for r in list_offers(store, "applied")] == ["3"]
    assert list_offers(store, "rejected") == []
    assert {r.job_id for r in list_offers(store, None)} == {"1", "2", "3"}


def test_list_offers_empty_store():
    assert list_offers(InMemoryOfferStore()) == []
