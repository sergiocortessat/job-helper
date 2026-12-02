import sqlite3
from datetime import datetime

from job_helper.application.ports import SeenStore
from job_helper.infrastructure.sqlite_store import SqliteSeenStore

FIRST = datetime(2026, 1, 2, 10, 0, 0)
SECOND = datetime(2026, 1, 3, 11, 30, 0)


def _row(path, job_id):
    with sqlite3.connect(path) as conn:
        return conn.execute(
            "SELECT first_seen, score, excluded_rule FROM seen WHERE job_id = ?", (job_id,)
        ).fetchone()


def test_record_and_is_seen(tmp_path):
    store = SqliteSeenStore(tmp_path / "seen.db")

    assert store.is_seen("job-1") is False

    store.record("job-1", score=7.5, excluded_rule=None, seen_at=FIRST)

    assert store.is_seen("job-1") is True
    assert store.is_seen("job-2") is False


def test_persists_between_instances(tmp_path):
    path = tmp_path / "seen.db"
    SqliteSeenStore(path).record("job-1", score=None, excluded_rule="salary", seen_at=FIRST)

    assert SqliteSeenStore(path).is_seen("job-1") is True


def test_record_twice_keeps_first_seen_updates_score(tmp_path):
    path = tmp_path / "seen.db"
    store = SqliteSeenStore(path)

    store.record("job-1", score=3.0, excluded_rule="salary", seen_at=FIRST)
    store.record("job-1", score=8.0, excluded_rule=None, seen_at=SECOND)

    assert _row(path, "job-1") == (FIRST.isoformat(), 8.0, None)
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM seen").fetchone() == (1,)


def test_creates_parent_directory(tmp_path):
    path = tmp_path / "nested" / "data" / "seen.db"

    SqliteSeenStore(path)

    assert path.is_file()


def test_complies_with_seen_store_protocol(tmp_path):
    store: SeenStore = SqliteSeenStore(tmp_path / "seen.db")

    store.record("job-1", score=1.0, excluded_rule=None, seen_at=FIRST)

    assert store.is_seen("job-1")
