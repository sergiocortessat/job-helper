from datetime import datetime

import pytest

from job_helper.application.offer_state import (
    list_offers,
    mark_offer,
    offer_url,
    parse_job_ref,
    reopen_offer,
)
from job_helper.application.ports import OfferStateStore
from job_helper.domain.models import OfferRecord, OfferState
from job_helper.shared.errors import InvalidJobRefError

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


def test_in_memory_store_satisfies_the_port():
    store: OfferStateStore = InMemoryOfferStore()

    assert store.get("1") is None


def test_offer_url():
    assert offer_url("4012345678") == "https://www.linkedin.com/jobs/view/4012345678/"


@pytest.mark.parametrize(
    "ref",
    [
        "4012345678",
        "https://www.linkedin.com/jobs/view/4012345678/",
        "https://www.linkedin.com/jobs/view/4012345678",
        "https://www.linkedin.com/jobs/view/4012345678/?trackingId=abc",
        "https://www.linkedin.com/jobs/view/backend-engineer-at-acme-4012345678/",
        "https://es.linkedin.com/jobs/view/4012345678/",
        "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=4012345678",
        "https://www.linkedin.com/jobs/search/?keywords=python&currentJobId=4012345678&x=1",
        "www.linkedin.com/jobs/view/4012345678/",
    ],
)
def test_parse_job_ref_valid(ref):
    assert parse_job_ref(ref) == "4012345678"


@pytest.mark.parametrize(
    "ref",
    [
        "",
        " ",
        "abc",
        "12a45",
        " 4012345678",
        "4012345678 ",
        "-5",
        "https://www.linkedin.com/jobs/",
        "https://www.linkedin.com/jobs/view/",
        "https://www.linkedin.com/jobs/search/?currentJobId=abc",
        "https://www.linkedin.com/in/someone/",
        "https://example.com/jobs/view/4012345678/",
        "https://notlinkedin.com/jobs/view/4012345678/",
        "https://www.linkedin.com.evil.com/jobs/view/4012345678/",
    ],
)
def test_parse_job_ref_invalid(ref):
    with pytest.raises(InvalidJobRefError) as info:
        parse_job_ref(ref)

    assert info.value.code == "INVALID_JOB_REF"
    assert info.value.ref == ref


def test_mark_offer_existing():
    store = InMemoryOfferStore([_scored("4012345678")])

    result = mark_offer(store, "4012345678", "applied", MARKED_AT)

    assert result.state == "applied"
    assert result.marked_at == MARKED_AT
    assert result.first_seen == SEEN_AT
    assert result.score == 7.5
    assert result.title == "Backend Engineer"
    assert result.company == "Acme"
    assert result.url == "https://example.com/1"
    assert store.get("4012345678") == result


def test_mark_offer_rejected_over_applied():
    store = InMemoryOfferStore([_scored("4012345678")])
    mark_offer(store, "4012345678", "applied", MARKED_AT)

    result = mark_offer(store, "4012345678", "rejected", datetime(2026, 12, 6, 8, 0))

    assert result.state == "rejected"
    assert result.marked_at == datetime(2026, 12, 6, 8, 0)
    assert result.first_seen == SEEN_AT


def test_mark_offer_creates_missing():
    store = InMemoryOfferStore()

    result = mark_offer(store, "4012345678", "applied", MARKED_AT)

    assert result.job_id == "4012345678"
    assert result.state == "applied"
    assert result.first_seen == MARKED_AT
    assert result.marked_at == MARKED_AT
    assert result.score is None
    assert result.title is None
    assert store.get("4012345678") == result


def test_mark_offer_accepts_url():
    store = InMemoryOfferStore()

    result = mark_offer(
        store, "https://www.linkedin.com/jobs/view/acme-role-4012345678/", "applied", MARKED_AT
    )

    assert result.job_id == "4012345678"
    assert store.get("4012345678") is not None


def test_mark_offer_invalid_ref_leaves_store_untouched():
    store = InMemoryOfferStore([_scored("1")])

    with pytest.raises(InvalidJobRefError) as info:
        mark_offer(store, "no-es-una-oferta", "applied", MARKED_AT)

    assert info.value.ref == "no-es-una-oferta"
    assert store.calls == []
    assert list(store.records) == ["1"]


def test_reopen_offer():
    store = InMemoryOfferStore([_scored("4012345678")])

    assert reopen_offer(store, "4012345678") is True

    assert store.get("4012345678") is None
    assert store.is_seen("4012345678") is False


def test_reopen_offer_from_url():
    store = InMemoryOfferStore([_scored("4012345678")])

    assert reopen_offer(store, "https://www.linkedin.com/jobs/view/4012345678/") is True
    assert store.get("4012345678") is None


def test_reopen_offer_missing_returns_false():
    store = InMemoryOfferStore([_scored("1")])

    assert reopen_offer(store, "999") is False
    assert list(store.records) == ["1"]


def test_reopen_offer_invalid_ref_leaves_store_untouched():
    store = InMemoryOfferStore([_scored("1")])

    with pytest.raises(InvalidJobRefError):
        reopen_offer(store, "abc")

    assert store.calls == []
    assert list(store.records) == ["1"]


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
