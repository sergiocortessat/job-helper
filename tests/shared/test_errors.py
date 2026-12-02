import pytest
from pydantic import BaseModel, ValidationError, field_validator

from job_helper.shared.errors import ErrorDetail, InvalidCriteriaError, JobHelperError


class _Rubric(BaseModel):
    weights: dict[str, int]

    @field_validator("weights")
    @classmethod
    def _sum_100(cls, value: dict[str, int]) -> dict[str, int]:
        if sum(value.values()) != 100:
            raise ValueError("los pesos deben sumar 100")
        return value


class _Config(BaseModel):
    rubric: _Rubric


def _validation_error(data: dict) -> ValidationError:
    with pytest.raises(ValidationError) as info:
        _Config.model_validate(data)
    return info.value


def test_invalid_criteria_from_validation_error():
    weights = {"stack": 10}
    error = _validation_error({"rubric": {"weights": weights}})

    result = InvalidCriteriaError.from_validation_error(error, "config/criteria.yaml")

    assert isinstance(result, JobHelperError)
    assert result.kind == "VALIDATION"
    assert result.code == "INVALID_CRITERIA"
    assert result.source == "config/criteria.yaml"
    assert len(result.details) == 1
    detail = result.details[0]
    assert detail.field == "rubric.weights"
    assert "los pesos deben sumar 100" in detail.message
    assert detail.value == weights

    text = str(result)
    assert "config/criteria.yaml" in text
    assert "rubric.weights" in text
    assert detail.message in text


def test_from_validation_error_one_detail_per_error_with_index_path():
    class _Search(BaseModel):
        keywords: list[str]

    class _Searches(BaseModel):
        searches: list[_Search]

    with pytest.raises(ValidationError) as info:
        _Searches.model_validate({"searches": [{"keywords": ["python"]}, {"keywords": 3}]})

    result = InvalidCriteriaError.from_validation_error(info.value, "criteria.yaml")

    assert [detail.field for detail in result.details] == ["searches.1.keywords"]


def test_invalid_criteria_accepts_pathlike_source(tmp_path):
    path = tmp_path / "criteria.yaml"
    error = InvalidCriteriaError(path, [ErrorDetail(field=None, message="YAML roto")])

    assert error.source == str(path)
    assert str(path) in str(error)
    assert "YAML roto" in str(error)


def test_error_detail_is_frozen():
    detail = ErrorDetail(field="rubric.weights", message="mal")

    assert detail.value is None
    with pytest.raises(ValidationError):
        detail.message = "otro"
