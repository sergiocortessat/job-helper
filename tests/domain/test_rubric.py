from pathlib import Path

import pytest
import yaml

from job_helper.domain.criteria import Criteria, RubricWeights, Thresholds
from job_helper.domain.models import JobPosting, RankedJob, SubScores
from job_helper.domain.rubric import rank, weighted_total

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "criteria.example.yaml"

CRITERIA = Criteria.model_validate(yaml.safe_load(TEMPLATE.read_text(encoding="utf-8")))
WEIGHTS = CRITERIA.rubric.weights
THRESHOLDS = CRITERIA.thresholds


def subscores(**changes) -> SubScores:
    notes = {
        "stack": 8,
        "seniority": 8,
        "workplace_location": 8,
        "salary": 8,
        "company_size": 8,
    }
    return SubScores(**{**notes, **changes})


def ranked(job_id: str, total: float) -> RankedJob:
    posting = JobPosting(
        job_id=job_id,
        title="Backend Python",
        company="Nubes Ficticias de Valencia S.L.",
        location="Valencia, Comunidad Valenciana, España",
        workplace="hybrid",
        is_repost=False,
        url=f"https://example.com/jobs/{job_id}",
    )
    return RankedJob(posting=posting, total=total, subscores=subscores())


def ids(jobs: list[RankedJob]) -> list[str]:
    return [job.posting.job_id for job in jobs]


def test_template_weights_and_thresholds():
    assert WEIGHTS.model_dump() == {
        "stack": 40,
        "seniority": 20,
        "workplace_location": 20,
        "salary": 12,
        "company_size": 8,
    }
    assert THRESHOLDS.min_score == 65
    assert THRESHOLDS.top_n == 5


def test_weighted_total_with_salary():
    scores = subscores(stack=9, seniority=7, workplace_location=8, salary=6, company_size=4)
    expected = 10 * (40 * 9 + 20 * 7 + 20 * 8 + 12 * 6 + 8 * 4) / 100

    assert weighted_total(scores, WEIGHTS) == pytest.approx(expected)
    assert weighted_total(scores, WEIGHTS) == pytest.approx(76.4)


def test_weighted_total_five_notes():
    assert set(WEIGHTS.model_dump()) == set(SubScores.model_fields) - {"reasons", "uncited"}
    assert sum(WEIGHTS.model_dump().values()) == 100
    assert weighted_total(subscores(), WEIGHTS) == pytest.approx(80)


def test_weighted_total_all_tens_is_100():
    scores = subscores(stack=10, seniority=10, workplace_location=10, salary=10, company_size=10)

    assert weighted_total(scores, WEIGHTS) == pytest.approx(100)


def test_weighted_total_all_zeros_is_0():
    scores = subscores(stack=0, seniority=0, workplace_location=0, salary=0, company_size=0)

    assert weighted_total(scores, WEIGHTS) == 0


def test_weighted_total_without_salary_renormalizes():
    assert weighted_total(subscores(salary=None), WEIGHTS) == pytest.approx(80)


def test_weighted_total_without_salary_does_not_penalize():
    with_salary = weighted_total(subscores(salary=8), WEIGHTS)
    without_salary = weighted_total(subscores(salary=None), WEIGHTS)

    assert without_salary == pytest.approx(with_salary)


def test_weighted_total_without_salary_uses_remaining_weights():
    scores = subscores(stack=10, seniority=0, workplace_location=0, salary=None, company_size=0)

    assert weighted_total(scores, WEIGHTS) == pytest.approx(10 * 40 * 10 / 88)


def test_weighted_total_zero_remaining_weights_is_0():
    weights = RubricWeights(stack=0, seniority=0, workplace_location=0, salary=100, company_size=0)

    assert weighted_total(subscores(salary=None), weights) == 0.0


def test_rank_returns_fewer_than_top_n():
    candidates = [
        ranked("a", 40),
        ranked("b", 70),
        ranked("c", 64.9),
        ranked("d", 90),
        ranked("e", 10),
        ranked("f", 65),
        ranked("g", 50),
    ]

    result = rank(candidates, THRESHOLDS)

    assert ids(result) == ["d", "b", "f"]
    assert [job.total for job in result] == [90, 70, 65]


def test_rank_threshold_is_inclusive():
    result = rank([ranked("below", 64.99), ranked("at", 65)], THRESHOLDS)

    assert ids(result) == ["at"]


def test_rank_stable_and_cut():
    candidates = [
        ranked("a", 70),
        ranked("b", 80),
        ranked("tie-first", 85),
        ranked("c", 66),
        ranked("tie-second", 85),
        ranked("d", 95),
        ranked("e", 75),
    ]

    result = rank(candidates, THRESHOLDS)

    assert ids(result) == ["d", "tie-first", "tie-second", "b", "e"]
    assert len(result) == THRESHOLDS.top_n


def test_rank_tie_at_cut_keeps_input_order():
    candidates = [ranked(f"j{i}", 70) for i in range(7)]

    result = rank(candidates, THRESHOLDS)

    assert ids(result) == ["j0", "j1", "j2", "j3", "j4"]


def test_rank_accepts_any_iterable():
    result = rank((job for job in [ranked("a", 70), ranked("b", 90)]), THRESHOLDS)

    assert ids(result) == ["b", "a"]


def test_rank_custom_top_n():
    thresholds = Thresholds(min_score=0, top_n=2)

    result = rank([ranked("a", 1), ranked("b", 3), ranked("c", 2)], thresholds)

    assert ids(result) == ["b", "c"]


def test_rank_empty_list_returns_empty_list():
    assert rank([], THRESHOLDS) == []
