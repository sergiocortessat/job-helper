from pathlib import Path

import httpx
import pytest
import yaml
from langchain_core.exceptions import OutputParserException
from langchain_core.output_parsers import PydanticOutputParser
from langchain_ollama import ChatOllama
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria
from job_helper.domain.models import JobPosting, SubScores
from job_helper.infrastructure import ollama_scorer
from job_helper.infrastructure.ollama_scorer import (
    OllamaScorer,
    ScoreResponse,
    build_ollama_chat,
    check_ollama,
    release_ollama,
)
from job_helper.shared.errors import InvalidScoreError, ScorerUnavailableError

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "templates" / "criteria.example.yaml"
CRITERIA = Criteria.model_validate(yaml.safe_load(TEMPLATE.read_text(encoding="utf-8")))
NOTES = ("stack", "seniority", "workplace_location", "salary", "company_size")
BASE_URL = "http://localhost:11434"
MODEL = "qwen3:8b"

POSTING = JobPosting(
    job_id="42",
    title="Ingeniero Backend Python",
    company="Nubes Ficticias de Valencia S.L.",
    location="Valencia, España",
    workplace="hybrid",
    description="Construirás APIs con FastAPI y PostgreSQL.",
    is_repost=False,
    url="https://example.com/jobs/42",
    employee_range="51-200",
)
PROFILE = "# Perfil\nDesarrollador Python con diez años de experiencia."


def payload(**changes):
    data = {name: {"score": 7, "reason": f"motivo {name}"} for name in NOTES}
    data.update(changes)
    return data


class FakeChat:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        if self.error is not None:
            raise self.error
        return self.result


def scorer(chat):
    return OllamaScorer(chat, base_url=BASE_URL, model=MODEL)


def run(chat, posting=POSTING):
    return scorer(chat).score(posting, PROFILE, CRITERIA)


def test_five_notes_response():
    result = run(FakeChat(ScoreResponse.model_validate(payload())))

    assert isinstance(result, SubScores)
    assert result.stack == 7
    assert result.company_size == 7
    assert set(result.reasons) == set(NOTES)
    assert "company_trust" not in result.reasons
    assert result.reasons["stack"] == "motivo stack"


def cited_payload(**changes):
    data = {
        name: {"score": 7, "reason": f"motivo {name}", "evidence": "FastAPI y PostgreSQL"}
        for name in NOTES
    }
    data.update(changes)
    return data


def test_evidence_found_ignoring_case_and_spaces():
    result = run(FakeChat(cited_payload()))

    assert result.uncited == ()


def test_missing_or_foreign_evidence_marks_note():
    data = cited_payload(
        stack={"score": 7, "reason": "r"},
        seniority={"score": 7, "reason": "r", "evidence": "Django"},
        workplace_location={"score": 7, "reason": "r", "evidence": "  "},
    )

    result = run(FakeChat(data))

    assert result.uncited == ("stack", "seniority", "workplace_location")
    assert result.stack == 7


def test_evidence_can_come_from_any_offer_field():
    data = cited_payload(company_size={"score": 5, "reason": "r", "evidence": "51-200"})

    assert run(FakeChat(data)).uncited == ()


def test_null_salary_not_marked():
    data = cited_payload(salary={"score": None, "reason": "sin cifra"})

    result = run(FakeChat(data))

    assert result.salary is None
    assert "salary" not in result.uncited


def test_scored_salary_without_evidence_is_marked():
    data = cited_payload(salary={"score": 6, "reason": "r"})

    assert run(FakeChat(data)).uncited == ("salary",)


def test_score_accepts_dict_response():
    result = run(FakeChat(payload()))

    assert result.seniority == 7


def test_score_keeps_salary_none():
    result = run(FakeChat(payload(salary={"score": None, "reason": "sin salario"})))

    assert result.salary is None
    assert result.reasons["salary"] == "sin salario"


def test_prompt_contains_profile_locations_and_posting():
    chat = FakeChat(payload())
    run(chat)

    text = "\n".join(content for _, content in chat.calls[0])
    assert PROFILE in text
    for name in CRITERIA.locations:
        assert name in text
    assert POSTING.title in text
    assert POSTING.description in text
    assert "Idiomas aceptados" in text


def prompt_text(posting):
    chat = FakeChat(payload())
    run(chat, posting)
    return "\n".join(content for _, content in chat.calls[0])


def test_prompt_uses_employee_range():
    text = prompt_text(POSTING)

    assert "## Empresa" not in text
    assert "employee_range: 51-200" in text.split("## Oferta", 1)[1]


def test_prompt_never_mentions_company_trust():
    assert "company_trust" not in prompt_text(POSTING)


def test_missing_company_size_raises_invalid_score():
    data = payload()
    del data["company_size"]

    with pytest.raises(InvalidScoreError) as info:
        run(FakeChat(data))

    assert any(d.field == "company_size" for d in info.value.details)


def test_prompt_marks_missing_employee_range():
    text = prompt_text(POSTING.model_copy(update={"employee_range": None}))

    assert "## Empresa" not in text
    assert "employee_range: no consta" in text


def test_prompt_puts_offer_before_profile_with_guide():
    text = prompt_text(POSTING)

    offer = text.index("## Oferta")
    criteria = text.index("## Criterios")
    profile = text.index("## Perfil (lo que busca la persona)")
    guide = text.index("## Guía de notas")
    assert offer < criteria < profile < guide
    assert text.index(PROFILE) > profile
    for name in NOTES:
        assert f"- {name}:" in text[guide:]
    assert text[guide:].count("10 si") == 5
    assert text[guide:].count("5 si") == 5
    assert text[guide:].count("0 si") >= 5


def test_system_prompt_demands_literal_evidence_and_offer_only_reasons():
    chat = FakeChat(payload())
    run(chat)

    system = chat.calls[0][0][1]
    assert "evidence" in system
    assert "literal" in system
    assert "no consta" in system
    assert "salary_text" in system
    assert "null" in system


def test_prompt_asks_short_contrasting_reasons():
    chat = FakeChat(payload())
    run(chat)

    system = chat.calls[0][0][1]
    assert "como mucho 2 frases" in system
    assert "la oferta pide" in system
    assert "la persona" in system
    assert "No deduzcas lo que la oferta no dice" in system
    assert "frases del perfil" in system
    assert "Cada motivo dice solo lo que pone la oferta" not in system


def test_missing_offer_field_is_not_a_citation():
    posting = POSTING.model_copy(update={"employee_range": None})
    data = cited_payload(company_size={"score": 5, "reason": "r", "evidence": "no consta"})

    assert run(FakeChat(data), posting).uncited == ("company_size",)


def test_missing_field_with_its_name_is_not_a_citation():
    posting = POSTING.model_copy(update={"employee_range": None})
    evidence = "employee_range: no consta"
    data = cited_payload(company_size={"score": 5, "reason": "r", "evidence": evidence})

    assert run(FakeChat(data), posting).uncited == ("company_size",)


def test_evidence_with_field_name_is_cited():
    posting = POSTING.model_copy(update={"employee_range": "11-50"})
    data = cited_payload(
        company_size={"score": 5, "reason": "r", "evidence": "employee_range: 11-50"}
    )

    assert run(FakeChat(data), posting).uncited == ()


def test_system_prompt_scores_company_size_with_employee_range():
    chat = FakeChat(payload())
    run(chat)

    system = chat.calls[0][0][1]
    assert "company_size" in system
    assert "employee_range" in system


@pytest.mark.parametrize("bad", [11, -1])
def test_score_out_of_range_raises_invalid_score(bad):
    chat = FakeChat(payload(stack={"score": bad, "reason": "x"}))

    with pytest.raises(InvalidScoreError) as info:
        run(chat)

    assert info.value.code == "INVALID_SCORE"
    assert info.value.job_id == "42"
    assert info.value.details[0].field == "job_id"
    assert info.value.details[0].value == "42"
    assert any(d.field == "stack.score" for d in info.value.details)
    assert isinstance(info.value.__cause__, ValidationError)


def test_missing_note_raises_invalid_score():
    data = payload()
    del data["seniority"]

    with pytest.raises(InvalidScoreError) as info:
        run(FakeChat(data))

    assert any(d.field == "seniority" for d in info.value.details)


def test_validation_error_from_chat_is_chained():
    with pytest.raises(ValidationError) as caught:
        ScoreResponse.model_validate({})

    with pytest.raises(InvalidScoreError) as info:
        run(FakeChat(error=caught.value))

    assert info.value.__cause__ is caught.value
    assert info.value.details[0].value == "42"


def test_output_parser_error_raises_invalid_score():
    error = OutputParserException("no es JSON")

    with pytest.raises(InvalidScoreError) as info:
        run(FakeChat(error=error))

    assert info.value.job_id == "42"
    assert info.value.__cause__ is error


@pytest.mark.parametrize(
    "error",
    [httpx.ConnectError("sin conexión"), ConnectionError("rechazada"), OSError("red caída")],
)
def test_connection_error_raises_scorer_unavailable(error):
    with pytest.raises(ScorerUnavailableError) as info:
        run(FakeChat(error=error))

    assert info.value.code == "SCORER_UNAVAILABLE"
    assert info.value.base_url == BASE_URL
    assert info.value.model == MODEL
    assert {d.field for d in info.value.details} == {"base_url", "model"}
    assert info.value.__cause__ is error


def test_ollama_response_error_raises_scorer_unavailable():
    error = ollama_scorer.ollama.ResponseError("model not found", 404)

    with pytest.raises(ScorerUnavailableError) as info:
        run(FakeChat(error=error))

    assert info.value.__cause__ is error


def test_repr_shows_model_and_url():
    assert MODEL in repr(scorer(FakeChat()))
    assert BASE_URL in repr(scorer(FakeChat()))


class FakeTags:
    def __init__(self, body=None, error=None, status=200):
        self.body = body
        self.error = error
        self.status = status
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        if self.error is not None:
            raise self.error
        request = httpx.Request("GET", url)
        return httpx.Response(self.status, json=self.body, request=request)


def use(monkeypatch, fake):
    monkeypatch.setattr(ollama_scorer.httpx, "get", fake.get)
    return fake


def test_check_ollama_passes_when_model_listed(monkeypatch):
    fake = use(monkeypatch, FakeTags({"models": [{"name": MODEL}]}))

    check_ollama(BASE_URL, MODEL)

    assert fake.urls == [f"{BASE_URL}/api/tags"]


def test_check_ollama_ignores_trailing_slash(monkeypatch):
    fake = use(monkeypatch, FakeTags({"models": [{"name": MODEL}]}))

    check_ollama(BASE_URL + "/", MODEL)

    assert fake.urls == [f"{BASE_URL}/api/tags"]


def test_check_ollama_untagged_model_means_latest(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "llama3:latest"}]}))

    check_ollama(BASE_URL, "llama3")


def test_check_ollama_untagged_listing_means_latest(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "llama3"}]}))

    check_ollama(BASE_URL, "llama3:latest")


def test_check_ollama_other_tag_is_missing(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "llama3:8b"}]}))

    with pytest.raises(ScorerUnavailableError) as info:
        check_ollama(BASE_URL, "llama3")

    assert info.value.model == "llama3"


def test_check_ollama_missing_model(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "otro:1b"}]}))

    with pytest.raises(ScorerUnavailableError) as info:
        check_ollama(BASE_URL, MODEL)

    assert info.value.code == "SCORER_UNAVAILABLE"
    assert info.value.base_url == BASE_URL


def test_check_ollama_empty_listing(monkeypatch):
    use(monkeypatch, FakeTags({"models": []}))

    with pytest.raises(ScorerUnavailableError):
        check_ollama(BASE_URL, MODEL)


def test_check_ollama_connection_failure(monkeypatch):
    error = httpx.ConnectError("sin conexión")
    use(monkeypatch, FakeTags(error=error))

    with pytest.raises(ScorerUnavailableError) as info:
        check_ollama(BASE_URL, MODEL)

    assert info.value.__cause__ is error


def test_check_ollama_http_error_status(monkeypatch):
    use(monkeypatch, FakeTags({"error": "boom"}, status=500))

    with pytest.raises(ScorerUnavailableError):
        check_ollama(BASE_URL, MODEL)


@pytest.mark.parametrize("body", [["no", "es", "objeto"], {"models": [{"sin": "nombre"}]}])
def test_check_ollama_malformed_body(monkeypatch, body):
    use(monkeypatch, FakeTags(body))

    with pytest.raises(ScorerUnavailableError):
        check_ollama(BASE_URL, MODEL)


def test_build_ollama_chat_configures_chat_without_contacting(monkeypatch):
    captured = {}

    def no_network(*args, **kwargs):
        raise AssertionError("build_ollama_chat no debe contactar con Ollama")

    monkeypatch.setattr(ollama_scorer.httpx, "get", no_network)
    monkeypatch.setattr(ollama_scorer.httpx, "post", no_network, raising=False)

    def spy(self, schema, **kwargs):
        captured["chat"] = self
        captured["schema"] = schema
        return "structured"

    monkeypatch.setattr(ChatOllama, "with_structured_output", spy)

    result = build_ollama_chat(MODEL, BASE_URL)

    chat = captured["chat"]
    assert result == "structured"
    assert chat.model == MODEL
    assert chat.base_url == BASE_URL
    assert chat.reasoning is False
    assert chat.temperature == 0
    assert captured["schema"] is ScoreResponse


def test_build_ollama_chat_returns_runnable():
    assert hasattr(build_ollama_chat(MODEL, BASE_URL), "invoke")


def test_build_ollama_chat_sets_num_predict(monkeypatch):
    captured = {}

    def spy(self, schema, **kwargs):
        captured["chat"] = self
        return "structured"

    monkeypatch.setattr(ChatOllama, "with_structured_output", spy)

    build_ollama_chat(MODEL, BASE_URL)

    assert captured["chat"].num_predict == 1500


def test_truncated_response_is_invalid_score():
    truncated = '{"stack": {"score": 7, "reason": "la oferta pide Python; la per'
    with pytest.raises(OutputParserException) as caught:
        PydanticOutputParser(pydantic_object=ScoreResponse).parse(truncated)

    with pytest.raises(InvalidScoreError) as info:
        run(FakeChat(error=caught.value))

    assert info.value.job_id == "42"
    assert info.value.__cause__ is caught.value


def test_release_ollama_unloads_with_keep_alive_zero(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs["json"]))
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(ollama_scorer.httpx, "post", fake_post)

    release_ollama(BASE_URL + "/", MODEL)

    assert calls == [(f"{BASE_URL}/api/generate", {"model": MODEL, "keep_alive": 0})]


def test_release_ollama_ignores_unreachable_server(monkeypatch):
    def fake_post(url, **kwargs):
        raise httpx.ConnectError("rechazada")

    monkeypatch.setattr(ollama_scorer.httpx, "post", fake_post)

    release_ollama(BASE_URL, MODEL)
