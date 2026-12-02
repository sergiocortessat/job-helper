import copy
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria
from job_helper.domain.models import Exclusion, JobPosting, SubScores

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "criteria.example.yaml"

EXCLUSION_LISTS = (
    "title_keywords",
    "description_keywords",
    "technologies",
    "seniority",
    "companies",
    "sectors",
    "contract_types",
)


def template_data() -> dict:
    return yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))


def error_locations(data: dict) -> list[tuple]:
    with pytest.raises(ValidationError) as info:
        Criteria.model_validate(data)
    return [tuple(error["loc"]) for error in info.value.errors()]


def with_value(path: tuple[str, ...], value) -> dict:
    data = copy.deepcopy(template_data())
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


def test_template_is_valid():
    criteria = Criteria.model_validate(template_data())

    assert criteria.languages.accepted == ["español", "inglés"]
    assert "required_languages" not in type(criteria.exclusions).model_fields
    assert criteria.rubric.weights.stack == 35
    assert criteria.pacing.between_actions_s.min == 4
    assert criteria.pacing.between_actions_s.max == 12


def test_weights_must_sum_100():
    data = with_value(("rubric", "weights", "stack"), 40)

    assert error_locations(data) == [("rubric", "weights")]


@pytest.mark.parametrize(
    "path",
    [
        ("typing_ms_per_char",),
        ("between_actions_s",),
        ("long_pause", "seconds"),
    ],
)
def test_range_min_not_above_max(path):
    data = template_data()
    target = data["pacing"]
    for key in path:
        target = target[key]
    target["min"], target["max"] = 12, 4

    assert error_locations(data) == [("pacing", *path)]


def test_range_min_equal_to_max_is_valid():
    data = with_value(("pacing", "between_actions_s"), {"min": 5, "max": 5})

    criteria = Criteria.model_validate(data)

    assert criteria.pacing.between_actions_s.min == criteria.pacing.between_actions_s.max == 5


def test_unknown_key_rejected():
    data = with_value(("exclusions", "required_languages"), ["alemán"])
    assert error_locations(data) == [("exclusions", "required_languages")]

    data = template_data()
    data["tresholds"] = data["thresholds"]
    assert error_locations(data) == [("tresholds",)]


def test_misspelled_section_reports_missing_section():
    data = template_data()
    data["tresholds"] = data.pop("thresholds")

    assert set(error_locations(data)) == {("tresholds",), ("thresholds",)}


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("thresholds", "top_n"), 0),
        (("thresholds", "min_score"), 120),
        (("thresholds", "min_score"), -1),
        (("limits", "max_jobs_opened"), 0),
        (("limits", "max_searches"), 0),
        (("pacing", "long_pause", "every_n_opens"), 0),
        (("rubric", "weights", "salary"), -1),
    ],
)
def test_limits_and_thresholds_bounds(path, value):
    data = with_value(path, value)

    locations = error_locations(data)

    assert path in locations


def test_missing_weight_rejected():
    data = template_data()
    del data["rubric"]["weights"]["company_size"]

    assert ("rubric", "weights", "company_size") in error_locations(data)


@pytest.mark.parametrize(
    "accepted",
    [
        ["español", "klingon"],
        [],
    ],
)
def test_accepted_language_in_vocabulary(accepted):
    data = with_value(("languages", "accepted"), accepted)

    assert error_locations(data) == [("languages", "accepted")]


def test_accepted_language_english_name_and_accents_are_valid():
    data = with_value(("languages", "accepted"), ["Spanish", "ingles"])

    criteria = Criteria.model_validate(data)

    assert criteria.languages.accepted == ["Spanish", "ingles"]


def test_exclusion_lists_default_to_empty():
    data = with_value(("exclusions",), {})

    criteria = Criteria.model_validate(data)

    for key in EXCLUSION_LISTS:
        assert getattr(criteria.exclusions, key) == [], key


@pytest.mark.parametrize(
    "section",
    ["searches", "exclusions", "languages", "rubric", "thresholds", "limits", "pacing"],
)
def test_sections_are_required(section):
    data = template_data()
    del data[section]

    assert error_locations(data) == [(section,)]


def valid_subscores(**overrides) -> dict:
    values = {
        "stack": 8,
        "seniority": 7,
        "workplace_location": 10,
        "salary": None,
        "company_trust": 0,
        "company_size": 5,
    }
    values.update(overrides)
    return values


def test_subscores_accept_bounds_and_missing_salary():
    scores = SubScores(**valid_subscores(stack=0, workplace_location=10))

    assert scores.salary is None
    assert scores.reasons == {}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("stack", -0.1),
        ("seniority", 10.5),
        ("workplace_location", 11),
        ("salary", -1),
        ("salary", 11),
        ("company_trust", -1),
        ("company_size", 10.01),
    ],
)
def test_subscore_out_of_range_rejected(field, value):
    with pytest.raises(ValidationError) as info:
        SubScores(**valid_subscores(**{field: value}))

    assert [tuple(error["loc"]) for error in info.value.errors()] == [(field,)]


def sample_posting() -> JobPosting:
    return JobPosting(
        job_id="4000000001",
        title="Backend Python",
        company="Empresa Ficticia S.L.",
        location="Valencia",
        workplace="hybrid",
        is_repost=False,
        url="https://www.linkedin.com/jobs/view/4000000001/",
    )


@pytest.mark.parametrize(
    ("build", "field", "value"),
    [
        (lambda: Criteria.model_validate(template_data()), "thresholds", None),
        (lambda: Criteria.model_validate(template_data()).thresholds, "top_n", 3),
        (lambda: Criteria.model_validate(template_data()).languages, "accepted", []),
        (sample_posting, "title", "Otro título"),
        (lambda: SubScores(**valid_subscores()), "stack", 1),
        (lambda: Exclusion(rule="companies", matched="X"), "matched", "Y"),
    ],
)
def test_frozen_models_reject_assignment(build, field, value):
    instance = build()

    with pytest.raises(ValidationError):
        setattr(instance, field, value)


def test_posting_unread_fields_default_to_none():
    posting = sample_posting()

    for field in ("description", "salary_text", "seniority", "contract_type", "sector"):
        assert getattr(posting, field) is None, field
