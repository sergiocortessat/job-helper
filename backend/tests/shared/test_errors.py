import pytest
from pydantic import BaseModel, ValidationError, field_validator

from job_helper.shared.errors import (
    BrowserUnavailableError,
    ConfigNotFoundError,
    DataStoreError,
    ErrorDetail,
    InvalidCriteriaError,
    InvalidJobRefError,
    InvalidScoreError,
    InvalidTailorResponseError,
    JobHelperError,
    LimitReachedError,
    LoginRequiredError,
    OfferTextNotFoundError,
    PageStructureError,
    RunBlockedError,
    ScorerUnavailableError,
    SemanticMemoryError,
    UnknownModelProviderError,
)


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


def test_linkedin_errors_kind_and_code():
    cases = [
        (
            BrowserUnavailableError("http://127.0.0.1:9222", "rechazada"),
            "UNAVAILABLE",
            "BROWSER_UNAVAILABLE",
        ),
        (LoginRequiredError(), "UNAUTHENTICATED", "LOGIN_REQUIRED"),
        (RunBlockedError("captcha"), "UNAVAILABLE", "RUN_BLOCKED"),
        (LimitReachedError("limits.max_jobs_opened", 5), "LIMIT", "LIMIT_REACHED"),
        (PageStructureError("job", ["title", "company"]), "UNEXPECTED", "PAGE_STRUCTURE"),
    ]

    for error, kind, code in cases:
        assert isinstance(error, JobHelperError)
        assert error.kind == kind
        assert error.code == code


def test_linkedin_errors_keep_details():
    browser = BrowserUnavailableError("http://127.0.0.1:9222", "rechazada")
    assert browser.cdp_url == "http://127.0.0.1:9222"
    assert [(d.field, d.value) for d in browser.details] == [("cdp_url", "http://127.0.0.1:9222")]

    limit = LimitReachedError("limits.max_jobs_opened", 5)
    assert [(d.field, d.value) for d in limit.details] == [("limits.max_jobs_opened", 5)]
    assert "limits.max_jobs_opened" in str(limit)

    page = PageStructureError("job", ["title", "company"])
    assert [d.field for d in page.details] == ["title", "company"]
    assert "job" in str(page)

    login = LoginRequiredError()
    assert login.details == []
    assert "start-chrome.sh" in str(login)


def test_scorer_unavailable_error():
    error = ScorerUnavailableError("http://127.0.0.1:11434", "qwen3.5:9b", "modelo ausente")

    assert isinstance(error, JobHelperError)
    assert error.kind == "UNAVAILABLE"
    assert error.code == "SCORER_UNAVAILABLE"
    assert error.base_url == "http://127.0.0.1:11434"
    assert error.model == "qwen3.5:9b"
    assert [(d.field, d.value) for d in error.details] == [
        ("base_url", "http://127.0.0.1:11434"),
        ("model", "qwen3.5:9b"),
    ]
    assert "modelo ausente" in str(error)


def test_invalid_score_error():
    extra = ErrorDetail(field="stack", message="fuera de rango", value=11)

    error = InvalidScoreError("42", [extra])

    assert isinstance(error, JobHelperError)
    assert error.kind == "UNEXPECTED"
    assert error.code == "INVALID_SCORE"
    assert error.job_id == "42"
    assert error.details[0].field == "job_id"
    assert error.details[0].value == "42"
    assert error.details[1:] == [extra]
    assert "42" in str(error)


def test_invalid_score_from_validation_error_one_detail_per_field():
    class _Score(BaseModel):
        stack: float
        seniority: float

    with pytest.raises(ValidationError) as info:
        _Score.model_validate({"stack": "x", "seniority": None})

    error = InvalidScoreError.from_validation_error("42", info.value)

    assert error.code == "INVALID_SCORE"
    assert [d.field for d in error.details] == ["job_id", "stack", "seniority"]


def test_config_not_found_error(tmp_path):
    path = tmp_path / "config" / "profile.md"

    error = ConfigNotFoundError(path)

    assert isinstance(error, JobHelperError)
    assert error.kind == "NOT_FOUND"
    assert error.code == "CONFIG_NOT_FOUND"
    assert error.path == str(path)
    assert [(d.field, d.value) for d in error.details] == [("path", str(path))]
    assert str(path) in str(error)


def test_run_blocked_error_keeps_signal():
    error = RunBlockedError("checkpoint")

    assert isinstance(error, JobHelperError)
    assert not isinstance(error, LoginRequiredError)
    assert error.signal == "checkpoint"
    assert len(error.details) == 1
    assert error.details[0].field == "signal"
    assert error.details[0].value == "checkpoint"
    text = str(error)
    assert "checkpoint" in text
    assert "data/run-block" in text


def test_run_blocked_error_new_block_says_file_is_written():
    error = RunBlockedError("captcha")

    text = str(error)
    assert "captcha" in text
    assert "data/run-block" in text
    assert "se escribe" in text.lower()
    assert "ya existía" not in text


def test_run_blocked_error_already_blocked_does_not_say_file_is_written():
    new = RunBlockedError("captcha")
    existing = RunBlockedError("captcha", already_blocked=True)

    text = str(existing)
    assert "captcha" in text
    assert "data/run-block" in text
    assert "ya existía" in text
    assert "se escribe" not in text.lower()
    assert (existing.kind, existing.code) == (new.kind, new.code)
    assert existing.signal == new.signal == "captcha"
    assert existing.details == new.details


def test_invalid_job_ref_error():
    result = InvalidJobRefError("hola")

    assert isinstance(result, JobHelperError)
    assert result.kind == "VALIDATION"
    assert result.code == "INVALID_JOB_REF"
    assert result.ref == "hola"
    assert result.details[0].field == "ref"
    assert result.details[0].value == "hola"
    assert "hola" in str(result)


def test_semantic_memory_error():
    cause = OSError("bloqueado")
    try:
        raise SemanticMemoryError("qdrant bloqueado") from cause
    except SemanticMemoryError as error:
        result = error

    assert isinstance(result, JobHelperError)
    assert result.kind == "UNAVAILABLE"
    assert result.code == "SEMANTIC_MEMORY_UNAVAILABLE"
    assert result.__cause__ is cause
    assert result.details[0].field == "memory"
    assert "qdrant bloqueado" in str(result)


def test_data_store_error_has_code_and_store_detail():
    cause = OSError("permiso denegado")
    try:
        raise DataStoreError("runs.jsonl", "permiso denegado") from cause
    except DataStoreError as error:
        result = error

    assert isinstance(result, JobHelperError)
    assert result.kind == "UNAVAILABLE"
    assert result.code == "DATA_STORE_UNAVAILABLE"
    assert result.store == "runs.jsonl"
    assert result.__cause__ is cause
    assert [(d.field, d.message, d.value) for d in result.details] == [
        ("store", "permiso denegado", "runs.jsonl")
    ]
    text = str(result)
    assert "runs.jsonl" in text
    assert "permiso denegado" in text


def test_offer_text_not_found_has_kind_and_code():
    result = OfferTextNotFoundError("42")

    assert isinstance(result, JobHelperError)
    assert result.kind == "NOT_FOUND"
    assert result.code == "OFFER_TEXT_NOT_FOUND"
    assert result.job_id == "42"
    assert [(d.field, d.value) for d in result.details] == [("job_id", "42")]
    assert "42" in str(result)
    assert "texto" in str(result).casefold()


def test_invalid_tailor_response_has_kind_and_code():
    detail = ErrorDetail(field="ids", message="ids ajenos al maestro")
    result = InvalidTailorResponseError([detail])

    assert isinstance(result, JobHelperError)
    assert result.kind == "UNEXPECTED"
    assert result.code == "INVALID_TAILOR_RESPONSE"
    assert result.details == [detail]
    assert "ids" in str(result)
    assert "documentos" in str(result).casefold()


def test_invalid_tailor_response_from_validation_error_one_detail_per_field():
    class _Draft(BaseModel):
        summary: str
        ids: list[str]

    with pytest.raises(ValidationError) as info:
        _Draft.model_validate({"summary": None, "ids": "no-es-una-lista"})

    result = InvalidTailorResponseError.from_validation_error(info.value)

    assert result.code == "INVALID_TAILOR_RESPONSE"
    assert [detail.field for detail in result.details] == ["summary", "ids"]
    assert all(detail.message for detail in result.details)


def test_unknown_model_provider_error():
    error = UnknownModelProviderError("otro", ("ollama",))

    assert isinstance(error, JobHelperError)
    assert (error.kind, error.code) == ("VALIDATION", "UNKNOWN_MODEL_PROVIDER")
    assert "'otro'" in str(error)
    assert "ollama" in str(error)
    (detail,) = error.details
    assert (detail.field, detail.value) == ("MODEL_PROVIDER", "otro")
