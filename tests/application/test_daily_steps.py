from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from job_helper.application.daily_result import (
    CardOrigin,
    DailyResult,
    Discard,
    RunWarning,
    ScoreFailure,
    TopPosition,
)
from job_helper.application.daily_steps import (
    MARKED_STATES,
    MAX_SIMILAR,
    SIMILARITY_THRESHOLD,
    build_run_record,
    card_exclusion,
    finish,
    full_exclusion,
    new_cards,
    similar_marked_offers,
    to_ranked,
)
from job_helper.application.messages import warning_lines
from job_helper.application.offer_results import RelatedOffer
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

    candidates, discards = card_exclusion([ok, bad], CRITERIA, store, RUN_AT)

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

    discard = full_exclusion(bad, CRITERIA, store, RUN_AT)

    assert discard is not None
    assert (discard.phase, discard.rule, discard.matched) == ("full", "languages", "alemán")
    assert store.records == {"2": (None, "languages", RUN_AT)}


def test_full_exclusion_returns_none_and_records_nothing():
    store = MemoryStore()

    assert (
        full_exclusion(posting(description="FastAPI y PostgreSQL."), CRITERIA, store, RUN_AT)
        is None
    )
    assert store.records == {}


def test_to_ranked_records_total():
    store = MemoryStore()
    job = posting(salary_text="40.000 EUR")

    ranked = to_ranked(job, subscores(), CRITERIA, store, RUN_AT)

    assert isinstance(ranked, RankedJob)
    assert ranked.total == pytest.approx(80.0)
    assert ranked.posting == job
    assert store.records == {"1": (pytest.approx(80.0), None, RUN_AT)}


def test_to_ranked_keeps_salary_without_salary_text():
    store = MemoryStore()
    scores = subscores(salary=0, stack=10)
    job = posting(salary_text=None)

    ranked = to_ranked(job, scores, CRITERIA, store, RUN_AT)

    assert ranked.subscores.salary == 0
    expected = 10 * (40 * 10 + 20 * 8 + 20 * 8 + 12 * 0 + 8 * 8) / 100
    assert ranked.total == pytest.approx(expected)
    assert store.records["1"][0] == pytest.approx(expected)


def test_to_ranked_keeps_null_salary_out_of_total():
    store = MemoryStore()
    job = posting(salary_text=None)

    ranked = to_ranked(job, subscores(salary=None), CRITERIA, store, RUN_AT)

    assert ranked.subscores.salary is None
    assert ranked.total == pytest.approx(80.0)


def _ranked(job_id: str, total: float) -> RankedJob:
    return RankedJob(
        posting=posting(job_id=job_id, title=f"T{job_id}", url=f"https://example.com/{job_id}"),
        total=total,
        subscores=subscores(salary=None),
    )


def _finish(ranked, **changes) -> DailyResult:
    args = {
        "criteria": CRITERIA,
        "run_at": RUN_AT,
        "discards": [],
        "opened": 4,
        "already_seen": 2,
        "duplicates": 1,
        "limits_reached": ["limits.max_jobs_opened"],
        "score_errors": [ScoreFailure("9", "X", "INVALID_SCORE")],
        "warnings": [],
        "origins": defaultdict(lambda: CardOrigin(1, "python")),
        "unopened_by_limit": 0,
    }
    return finish(ranked, **{**args, **changes})


def test_finish_ranks_top():
    ranked = [_ranked(str(n), t) for n, t in enumerate([70, 90, 60, 80, 66, 65, 99], start=1)]

    result = _finish(ranked)

    assert [e.job_id for e in result.top] == ["7", "2", "4", "1", "5"]
    assert [e.total for e in result.top] == [99, 90, 80, 70, 66]
    assert result.min_score == CRITERIA.thresholds.min_score
    first = result.top[0]
    assert first.title == "T7"
    assert first.url == "https://example.com/7"
    assert list(first.scores) == [
        "stack",
        "seniority",
        "workplace_location",
        "salary",
        "company_size",
    ]
    assert first.scores["salary"] is None
    assert first.scores["stack"] == 8
    assert first.reasons == {"stack": "encaja"}


def test_finish_carries_counters_as_tuples():
    discard = Discard("2", "t", "c", "card", "companies", "x")

    result = _finish([_ranked("1", 90)], discards=[discard])

    assert result.run_at == RUN_AT
    assert result.discards == (discard,)
    assert (result.opened, result.already_seen, result.duplicates) == (4, 2, 1)
    assert result.limits_reached == ("limits.max_jobs_opened",)
    assert result.score_errors == (ScoreFailure("9", "X", "INVALID_SCORE"),)


def test_finish_without_passing_jobs_gives_empty_top():
    result = _finish([_ranked("1", 10)])

    assert result.top == ()


def test_finish_fills_position_and_search_from_origins():
    origins = {"1": CardOrigin(3, "python"), "2": CardOrigin(7, "backend")}

    result = _finish([_ranked("1", 90), _ranked("2", 80)], origins=origins)

    assert [(e.job_id, e.position, e.search) for e in result.top] == [
        ("1", 3, "python"),
        ("2", 7, "backend"),
    ]


def test_finish_carries_unopened_by_limit():
    assert _finish([_ranked("1", 90)], unopened_by_limit=4).unopened_by_limit == 4


def test_finish_carries_similar_offers_by_job_id():
    similar = {"1": [RelatedOffer("9", "Otra", "Acme", "applied", 0.9)]}

    result = _finish([_ranked("1", 90), _ranked("2", 80)], similar=similar)

    assert result.top[0].similar == (RelatedOffer("9", "Otra", "Acme", "applied", 0.9),)
    assert result.top[1].similar == ()


def test_finish_without_similar_gives_empty_tuples():
    assert _finish([_ranked("1", 90)]).top[0].similar == ()


class FakeMemory:
    def __init__(self, found):
        self.found = found
        self.calls = []

    def similar(self, posting, *, states, limit, threshold):
        self.calls.append((posting.job_id, tuple(states), limit, threshold))
        return list(self.found)

    def similar_to(self, job_id, *, limit):
        return None


def _similar(job_id, score, state="applied"):
    return RelatedOffer(job_id, f"T{job_id}", "Acme", state, score)


def test_similar_marked_offers_threshold_is_inclusive():
    memory = FakeMemory([_similar("a", 0.8), _similar("b", 0.79)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["a"]


def test_similar_marked_offers_sorts_most_similar_first():
    memory = FakeMemory([_similar("a", 0.81), _similar("b", 0.95, "rejected"), _similar("c", 0.9)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["b", "c", "a"]


def test_similar_marked_offers_keeps_at_most_max_similar():
    memory = FakeMemory([_similar(job_id, 0.8 + i / 100) for i, job_id in enumerate("abcde")])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["e", "d", "c"]


def test_similar_marked_offers_excludes_own_offer():
    memory = FakeMemory([_similar("a", 0.85), _similar("1", 0.99), _similar("b", 0.9)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["b", "a"]


def test_similar_marked_offers_keeps_only_marked_states():
    memory = FakeMemory(
        [
            _similar("a", 0.9, "seen"),
            _similar("b", 0.9, "discarded"),
            _similar("c", 0.9, "scored"),
            _similar("d", 0.9, "applied"),
        ]
    )

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["d"]


def test_similar_marked_offers_passes_threshold_to_memory():
    memory = FakeMemory([])

    similar_marked_offers(posting(), memory)

    assert [call[3] for call in memory.calls] == [0.8]


def test_similar_marked_offers_asks_memory_with_marked_states_limit_and_threshold():
    memory = FakeMemory([])

    similar_marked_offers(posting(), memory)

    assert memory.calls == [("1", ("applied", "rejected"), MAX_SIMILAR + 1, SIMILARITY_THRESHOLD)]


def test_similar_marked_offers_keeps_search_order_on_ties():
    memory = FakeMemory([_similar("b", 0.9), _similar("a", 0.9), _similar("c", 0.9)])

    assert [o.job_id for o in similar_marked_offers(posting(), memory)] == ["b", "a", "c"]


def test_marked_states_are_applied_and_rejected():
    assert MARKED_STATES == ("applied", "rejected")
    assert (SIMILARITY_THRESHOLD, MAX_SIMILAR) == (0.8, 3)


def test_similar_marked_offers_without_matches_is_empty():
    assert similar_marked_offers(posting(), FakeMemory([])) == ()


def test_memory_unavailable_warning_has_text():
    lines = warning_lines([RunWarning("memory_unavailable", "memoria", ())])

    assert any("Memoria semántica no disponible" in line for line in lines)


def _record(result, **changes):
    args = {
        "started_at": RUN_AT,
        "finished_at": datetime(2026, 12, 2, 9, 45, tzinfo=UTC),
        "pages": ["https://www.linkedin.com/jobs/search/"],
        "limits": {"max_jobs_opened": 2},
        "outcome": "completed",
        "signal": None,
        "error_code": None,
        "result": result,
    }
    return build_run_record(**{**args, **changes})


def test_build_run_record_completed_uses_result():
    result = _finish(
        [_ranked("1", 90)],
        origins={"1": CardOrigin(3, "python")},
        unopened_by_limit=5,
    )

    record = _record(result)

    assert record.outcome == "completed"
    assert record.started_at == RUN_AT
    assert record.pages == ("https://www.linkedin.com/jobs/search/",)
    assert record.limits == {"max_jobs_opened": 2}
    assert record.limits_reached == ("limits.max_jobs_opened",)
    assert record.unopened_by_limit == 5
    assert record.top == (TopPosition("1", 3, "python"),)
    assert record.signal is None
    assert record.error_code is None


def test_build_run_record_without_result_has_no_top_nor_unopened():
    record = _record(None, outcome="blocked", signal="captcha", error_code="RUN_BLOCKED")

    assert record.outcome == "blocked"
    assert record.signal == "captcha"
    assert record.error_code == "RUN_BLOCKED"
    assert record.unopened_by_limit is None
    assert record.top == ()
    assert record.limits_reached == ()


def test_record_state_and_metadata():
    store = MemoryStore()
    ok = posting(job_id="1", salary_text="40.000 EUR")
    bad = posting(job_id="2", title="Desarrollador PHP")

    card_exclusion([bad], CRITERIA, store, RUN_AT)
    to_ranked(ok, subscores(), CRITERIA, store, RUN_AT)

    assert store.records["2"][0] is None
    assert store.records["2"][1] == "title_keywords"
    assert store.meta["2"] == (bad.title, bad.company, bad.url)
    assert store.records["1"][1] is None
    assert store.records["1"][0] == pytest.approx(80.0)
    assert store.meta["1"] == (ok.title, ok.company, ok.url)


def test_entry_carries_uncited():
    marked = _ranked("1", 90).model_copy(
        update={"subscores": subscores(salary=None).model_copy(update={"uncited": ("stack",)})}
    )

    result = _finish([marked, _ranked("2", 80)])

    by_id = {e.job_id: e for e in result.top}
    assert by_id["1"].uncited == ("stack",)
    assert by_id["2"].uncited == ()
