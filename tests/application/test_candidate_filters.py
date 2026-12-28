from datetime import UTC, datetime
from pathlib import Path

import yaml

from job_helper.application.candidate_filters import card_exclusion, full_exclusion, new_cards
from job_helper.application.daily_result import Discard
from job_helper.domain.criteria import Criteria
from job_helper.domain.models import JobPosting

ROOT = Path(__file__).resolve().parents[2]


TEMPLATE = ROOT / "templates" / "criteria.example.yaml"


CRITERIA = Criteria.model_validate(yaml.safe_load(TEMPLATE.read_text(encoding="utf-8")))


RUN_AT = datetime(2026, 12, 2, 9, 30, tzinfo=UTC)


BASE = {
    "job_id": "1",
    "title": "Backend Python",
    "company": "Nubes Ficticias de Valencia S.L.",
    "location": "Valencia, Comunidad Valenciana, España",
    "workplace": "hybrid",
    "is_repost": False,
    "url": "https://example.com/jobs/1",
}


def posting(**changes) -> JobPosting:
    return JobPosting(**{**BASE, **changes})


class MemoryStore:
    def __init__(self, seen=()):
        self.seen = set(seen)
        self.records = {}
        self.meta = {}

    def is_seen(self, job_id):
        return job_id in self.seen or job_id in self.records

    def record(self, job_id, *, score, excluded_rule, seen_at, title=None, company=None, url=None):
        self.records[job_id] = (score, excluded_rule, seen_at)
        self.meta[job_id] = (title, company, url)


def test_new_cards_skips_seen_and_duplicates():
    store = MemoryStore(seen={"2"})
    cards = [
        posting(job_id="1"),
        posting(job_id="2"),
        posting(job_id="1", title="Repetida"),
        posting(job_id="3"),
    ]

    result = new_cards(cards, store)

    assert [c.job_id for c in result.kept] == ["1", "3"]
    assert result.kept[0].title == "Backend Python"
    assert result.already_seen == 1
    assert result.duplicates == 1
    assert store.records == {}


def test_new_cards_without_history_keeps_all():
    result = new_cards([posting(job_id="1"), posting(job_id="2")], MemoryStore())

    assert [c.job_id for c in result.kept] == ["1", "2"]
    assert (result.already_seen, result.duplicates) == (0, 0)


def test_card_exclusion_records_rule():
    store = MemoryStore()
    ok = posting(job_id="1")
    bad = posting(job_id="2", title="Desarrollador PHP")

    candidates, discards = card_exclusion([ok, bad], criteria=CRITERIA, store=store, run_at=RUN_AT)

    assert candidates == [ok]
    assert discards == [
        Discard(
            job_id="2",
            title="Desarrollador PHP",
            company=bad.company,
            phase="card",
            rule="title_keywords",
            matched="PHP",
        )
    ]
    assert store.records == {"2": (None, "title_keywords", RUN_AT)}


def test_full_exclusion_records_rule():
    store = MemoryStore()
    bad = posting(job_id="2", description="Alemán imprescindible.")

    discard = full_exclusion(bad, criteria=CRITERIA, store=store, run_at=RUN_AT)

    assert discard is not None
    assert (discard.phase, discard.rule, discard.matched) == ("full", "languages", "alemán")
    assert store.records == {"2": (None, "languages", RUN_AT)}


def test_full_exclusion_returns_none_and_records_nothing():
    store = MemoryStore()

    assert (
        full_exclusion(
            posting(description="FastAPI y PostgreSQL."),
            criteria=CRITERIA,
            store=store,
            run_at=RUN_AT,
        )
        is None
    )
    assert store.records == {}
