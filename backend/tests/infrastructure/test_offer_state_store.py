import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from langgraph.store.sqlite import SqliteStore

from job_helper.application.candidate_filters import new_cards
from job_helper.application.forget_result import ForgetCount
from job_helper.application.ports import OfferStateStore, SeenStore
from job_helper.domain.models import JobPosting, OfferState
from job_helper.infrastructure.offer_state_store import OfferStateStoreAdapter
from job_helper.shared.errors import DataStoreError

SEEN_AT = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
CUTOFF = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
BEFORE_CUTOFF = CUTOFF - timedelta(days=3)
AFTER_CUTOFF = CUTOFF + timedelta(days=3)
MARKED_AT = datetime(2026, 12, 5, 18, 30, tzinfo=UTC)
STATES: tuple[OfferState, ...] = ("seen", "discarded", "scored", "applied", "rejected")


@pytest.fixture
def store(tmp_path: Path):
    adapter = OfferStateStoreAdapter(tmp_path / "data" / "offer-state.sqlite")
    yield adapter
    adapter.close()


def _card(job_id: str) -> JobPosting:
    return JobPosting(
        job_id=job_id,
        title="Backend Python",
        company="Nubes Ficticias de Valencia S.L.",
        location="Valencia, Comunidad Valenciana, España",
        workplace="hybrid",
        is_repost=False,
        url=f"https://example.com/jobs/{job_id}",
    )


def _put_state(store: OfferStateStoreAdapter, job_id: str, state: OfferState) -> None:
    if state == "scored":
        store.record(job_id, score=70.0, excluded_rule=None, seen_at=SEEN_AT)
    elif state == "discarded":
        store.record(job_id, score=None, excluded_rule="rule", seen_at=SEEN_AT)
    elif state == "seen":
        store.record(job_id, score=None, excluded_rule=None, seen_at=SEEN_AT)
    else:
        store.mark(job_id, state, MARKED_AT)


def test_creates_missing_folder_and_file(tmp_path: Path):
    path = tmp_path / "a" / "b" / "offer-state.sqlite"
    adapter = OfferStateStoreAdapter(path)
    adapter.close()
    assert path.exists()


def test_satisfies_both_ports(store: OfferStateStoreAdapter):
    seen: SeenStore = store
    full: OfferStateStore = store
    assert seen is full
    for name in ("is_seen", "record", "get", "mark", "reopen", "list_offers"):
        assert callable(getattr(store, name))


def test_persists_between_instances(tmp_path: Path):
    path = tmp_path / "offer-state.sqlite"
    first = OfferStateStoreAdapter(path)
    first.record(
        "101",
        score=81.5,
        excluded_rule=None,
        seen_at=SEEN_AT,
        title="Backend",
        company="Acme",
        url="https://example.com/101",
    )
    first.close()
    second = OfferStateStoreAdapter(path)
    try:
        record = second.get("101")
        assert record is not None
        assert record.state == "scored"
        assert record.score == 81.5
        assert record.first_seen == SEEN_AT
        assert (record.title, record.company, record.url) == (
            "Backend",
            "Acme",
            "https://example.com/101",
        )
        assert second.is_seen("101")
    finally:
        second.close()


def test_record_state_from_arguments(store: OfferStateStoreAdapter):
    store.record("1", score=50.0, excluded_rule=None, seen_at=SEEN_AT)
    store.record("2", score=None, excluded_rule="r", seen_at=SEEN_AT)
    store.record("3", score=None, excluded_rule=None, seen_at=SEEN_AT)
    assert [store.get(i).state for i in ("1", "2", "3")] == ["scored", "discarded", "seen"]
    assert store.get("2").excluded_rule == "r"


def test_record_keeps_first_seen_and_marked_at(store: OfferStateStoreAdapter):
    store.record("1", score=None, excluded_rule=None, seen_at=SEEN_AT, title="T")
    store.mark("1", "applied", MARKED_AT)
    store.record("1", score=60.0, excluded_rule=None, seen_at=SEEN_AT + timedelta(days=3))
    record = store.get("1")
    assert record.first_seen == SEEN_AT
    assert record.marked_at == MARKED_AT
    assert record.title == "T"


def test_get_missing_is_none(store: OfferStateStoreAdapter):
    assert store.get("nope") is None
    assert not store.is_seen("nope")


def test_dedupe_skips_every_state(store: OfferStateStoreAdapter):
    ids = {state: str(100 + i) for i, state in enumerate(STATES)}
    for state, job_id in ids.items():
        _put_state(store, job_id, state)
        assert store.get(job_id).state == state
        assert store.is_seen(job_id)
    fresh = _card("999")
    cards = [_card(job_id) for job_id in ids.values()] + [fresh]
    result = new_cards(cards, store)
    assert result.kept == (fresh,)
    assert result.already_seen == len(STATES)


def test_mark_keeps_fields(store: OfferStateStoreAdapter):
    store.record(
        "7",
        score=77.0,
        excluded_rule=None,
        seen_at=SEEN_AT,
        title="T",
        company="C",
        url="https://example.com/7",
    )
    marked = store.mark("7", "applied", MARKED_AT)
    assert marked.state == "applied"
    assert marked.marked_at == MARKED_AT
    assert marked.first_seen == SEEN_AT
    assert (marked.score, marked.title, marked.company, marked.url) == (
        77.0,
        "T",
        "C",
        "https://example.com/7",
    )
    assert store.get("7") == marked
    assert store.mark("7", "rejected", MARKED_AT).state == "rejected"


def test_mark_creates_missing(store: OfferStateStoreAdapter):
    record = store.mark("55", "rejected", MARKED_AT)
    assert record.state == "rejected"
    assert record.first_seen == MARKED_AT
    assert record.marked_at == MARKED_AT
    assert record.score is None and record.title is None
    assert store.is_seen("55")


def test_reopen(store: OfferStateStoreAdapter):
    store.mark("5", "applied", MARKED_AT)
    assert store.reopen("5") is True
    assert store.get("5") is None
    assert not store.is_seen("5")
    assert store.reopen("5") is False
    assert store.reopen("never") is False


def test_list_offers_filters_and_paginates(store: OfferStateStoreAdapter):
    total = 250
    for i in range(total):
        store.mark(str(i), "applied" if i % 2 else "rejected", MARKED_AT + timedelta(minutes=i))
    store.record("s1", score=None, excluded_rule=None, seen_at=SEEN_AT)
    everything = store.list_offers()
    assert len(everything) == total + 1
    assert len({r.job_id for r in everything}) == total + 1
    assert everything[0].job_id == str(total - 1)
    assert len(store.list_offers("applied")) == total // 2
    assert len(store.list_offers("rejected")) == total // 2
    assert [r.job_id for r in store.list_offers("seen")] == ["s1"]
    assert store.list_offers("discarded") == []


def test_list_offers_more_than_ten(store: OfferStateStoreAdapter):
    for i in range(12):
        store.mark(str(i), "applied", MARKED_AT + timedelta(minutes=i))
    assert len(store.list_offers()) == 12


def test_list_offers_most_recent_first(store: OfferStateStoreAdapter):
    store.record("old", score=None, excluded_rule="r", seen_at=SEEN_AT)
    store.mark("new", "applied", MARKED_AT)
    store.record("mid", score=1.0, excluded_rule=None, seen_at=SEEN_AT + timedelta(days=1))
    assert [r.job_id for r in store.list_offers()] == ["new", "mid", "old"]


def test_list_empty(store: OfferStateStoreAdapter):
    assert store.list_offers() == []


def test_use_from_another_thread(store: OfferStateStoreAdapter):
    store.mark("t1", "applied", MARKED_AT)
    outcome: dict[str, object] = {}

    def work() -> None:
        try:
            store.record("t2", score=3.0, excluded_rule=None, seen_at=SEEN_AT)
            outcome["seen"] = store.is_seen("t1")
            outcome["listed"] = len(store.list_offers())
        except Exception as error:  # noqa: BLE001
            outcome["error"] = error

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    assert "error" not in outcome, outcome.get("error")
    assert outcome == {"seen": True, "listed": 2}
    assert store.get("t2").state == "scored"


def _put_raw(path: Path, key: str, value: dict) -> None:
    """Escribe un valor tal cual en el almacén, sin pasar por el adaptador."""
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    try:
        raw = SqliteStore(conn)
        raw.setup()
        raw.put(("offer_state",), key, value)
    finally:
        conn.close()


def test_forget_before_dry_run_counts_what_the_real_run_deletes(
    store: OfferStateStoreAdapter,
):
    store.record("old", score=None, excluded_rule=None, seen_at=BEFORE_CUTOFF)
    store.record("recent", score=None, excluded_rule=None, seen_at=AFTER_CUTOFF)

    dry = store.forget_before(CUTOFF, dry_run=True)

    assert dry == ForgetCount(affected=1)
    assert store.get("old") is not None
    real = store.forget_before(CUTOFF, dry_run=False)
    assert real == dry
    assert store.get("old") is None
    assert store.get("recent") is not None
    assert store.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=0)


def test_forget_before_keeps_a_record_exactly_at_the_cutoff(store: OfferStateStoreAdapter):
    store.record("at-cutoff", score=None, excluded_rule=None, seen_at=CUTOFF)

    assert store.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=0)
    assert store.get("at-cutoff") is not None


def test_forget_before_uses_marked_at_or_first_seen(store: OfferStateStoreAdapter):
    store.record("old-marked-recently", score=None, excluded_rule=None, seen_at=BEFORE_CUTOFF)
    store.mark("old-marked-recently", "applied", AFTER_CUTOFF)
    store.record("old-unmarked", score=None, excluded_rule=None, seen_at=BEFORE_CUTOFF)
    store.record("recent-unmarked", score=None, excluded_rule=None, seen_at=AFTER_CUTOFF)

    assert store.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=1)

    assert store.get("old-unmarked") is None
    assert store.get("old-marked-recently") is not None
    assert store.get("recent-unmarked") is not None


def test_forget_before_on_an_empty_store_is_zero(store: OfferStateStoreAdapter):
    assert store.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=0, unreadable=0)


def test_forget_before_keeps_records_with_an_unreadable_date(
    store: OfferStateStoreAdapter, tmp_path: Path
):
    path = tmp_path / "data" / "offer-state.sqlite"
    _put_raw(path, "bad-date", {"state": "seen", "first_seen": "no es fecha"})
    _put_raw(path, "no-date", {"state": "seen"})
    # El esquema no se valida: una fecha legible basta para borrar aunque el resto no cumpla.
    _put_raw(
        path,
        "broken-schema-old",
        {"state": "no-existe", "first_seen": BEFORE_CUTOFF.isoformat()},
    )

    result = store.forget_before(CUTOFF, dry_run=False)

    assert result == ForgetCount(affected=1, unreadable=2)
    assert store.is_seen("bad-date")
    assert store.is_seen("no-date")
    assert not store.is_seen("broken-schema-old")
    assert store.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=0, unreadable=2)


def test_forget_before_handles_more_than_one_page_of_records(store: OfferStateStoreAdapter):
    # Más de dos páginas: si se borrara durante la paginación se saltarían elementos.
    for index in range(250):
        store.record(f"old-{index}", score=None, excluded_rule=None, seen_at=BEFORE_CUTOFF)
    store.record("recent", score=None, excluded_rule=None, seen_at=AFTER_CUTOFF)

    assert store.forget_before(CUTOFF, dry_run=False) == ForgetCount(affected=250)
    assert [record.job_id for record in store.list_offers()] == ["recent"]


def test_forget_before_wraps_sqlite_error_in_data_store_error(store: OfferStateStoreAdapter):
    store.record("old", score=None, excluded_rule=None, seen_at=BEFORE_CUTOFF)
    store.close()

    with pytest.raises(DataStoreError) as error:
        store.forget_before(CUTOFF, dry_run=False)

    assert error.value.code == "DATA_STORE_UNAVAILABLE"
    assert error.value.store == "offers"
    assert isinstance(error.value.__cause__, sqlite3.Error)
