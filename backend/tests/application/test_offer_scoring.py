from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from job_helper.application.candidate_filters import card_exclusion
from job_helper.application.offer_scoring import to_ranked
from job_helper.domain.criteria import Criteria
from job_helper.domain.models import JobPosting, RankedJob, SubScores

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


def subscores(**changes) -> SubScores:
    values = {
        "stack": 8,
        "seniority": 8,
        "workplace_location": 8,
        "salary": 8,
        "company_size": 8,
        "reasons": {"stack": "encaja"},
    }
    return SubScores(**{**values, **changes})


def test_to_ranked_records_total():
    store = MemoryStore()
    job = posting(salary_text="40.000 EUR")

    ranked = to_ranked(job, subscores(), criteria=CRITERIA, store=store, run_at=RUN_AT)

    assert isinstance(ranked, RankedJob)
    assert ranked.total == pytest.approx(80.0)
    assert ranked.posting == job
    assert store.records == {"1": (pytest.approx(80.0), None, RUN_AT)}


def test_to_ranked_keeps_salary_without_salary_text():
    store = MemoryStore()
    scores = subscores(salary=0, stack=10)
    job = posting(salary_text=None)

    ranked = to_ranked(job, scores, criteria=CRITERIA, store=store, run_at=RUN_AT)

    assert ranked.subscores.salary == 0
    expected = 10 * (40 * 10 + 20 * 8 + 20 * 8 + 12 * 0 + 8 * 8) / 100
    assert ranked.total == pytest.approx(expected)
    assert store.records["1"][0] == pytest.approx(expected)


def test_to_ranked_keeps_null_salary_out_of_total():
    store = MemoryStore()
    job = posting(salary_text=None)

    ranked = to_ranked(job, subscores(salary=None), criteria=CRITERIA, store=store, run_at=RUN_AT)

    assert ranked.subscores.salary is None
    assert ranked.total == pytest.approx(80.0)


def test_record_state_and_metadata():
    store = MemoryStore()
    ok = posting(job_id="1", salary_text="40.000 EUR")
    bad = posting(job_id="2", title="Desarrollador PHP")

    card_exclusion([bad], criteria=CRITERIA, store=store, run_at=RUN_AT)
    to_ranked(ok, subscores(), criteria=CRITERIA, store=store, run_at=RUN_AT)

    assert store.records["2"][0] is None
    assert store.records["2"][1] == "title_keywords"
    assert store.meta["2"] == (bad.title, bad.company, bad.url)
    assert store.records["1"][1] is None
    assert store.records["1"][0] == pytest.approx(80.0)
    assert store.meta["1"] == (ok.title, ok.company, ok.url)
