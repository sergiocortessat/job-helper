from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import yaml

from job_helper.application.daily_outcome import finish
from job_helper.application.daily_result import (
    CardOrigin,
    DailyResult,
    ScoreFailure,
    TopPosition,
)
from job_helper.application.run_record import build_run_record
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
