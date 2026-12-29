from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import yaml

from job_helper.application.daily_outcome import finish
from job_helper.application.daily_result import (
    CardOrigin,
    DailyResult,
    Discard,
    ScoreFailure,
)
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


def test_entry_carries_uncited():
    marked = _ranked("1", 90).model_copy(
        update={"subscores": subscores(salary=None).model_copy(update={"uncited": ("stack",)})}
    )

    result = _finish([marked, _ranked("2", 80)])

    by_id = {e.job_id: e for e in result.top}
    assert by_id["1"].uncited == ("stack",)
    assert by_id["2"].uncited == ()
