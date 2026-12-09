from pathlib import Path

import httpx
import pytest
from langchain_core.exceptions import OutputParserException
from langchain_ollama import ChatOllama
from pydantic import ValidationError

from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.master import parse_master
from job_helper.infrastructure import ollama_tailor
from job_helper.infrastructure.ollama_tailor import (
    CvResponse,
    LetterResponse,
    OllamaTailorModel,
    build_tailor_chats,
)
from job_helper.shared.errors import InvalidTailorResponseError, ScorerUnavailableError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
MASTER = parse_master((FIXTURES / "master_cv.md").read_text(encoding="utf-8"))
BASE_URL = "http://localhost:11434"
MODEL = "qwen3.5:9b"
OFFER_TEXT = "Puesto Beta en Empresa Falsa. Descripción de la oferta."


class FakeChat:
    """Chat falso de salida estructurada: anota las llamadas y devuelve un resultado o falla."""

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def invoke(self, messages):
        self.calls.append(messages)
        if self.error is not None:
            raise self.error
        return self.result


def cv_payload(**changes):
    data = {
        "analysis": "análisis de la oferta",
        "summary": "Resumen adaptado",
        "skills": ("skill-backend",),
        "ids": ("proj-alpha", "role-beta"),
    }
    data.update(changes)
    return data


def letter_payload(**changes):
    data = {"paragraphs": ("Apertura", "Relevancia", "Motivación"), "ids": ("proj-alpha",)}
    data.update(changes)
    return data


def model(cv_chat, letter_chat=None):
    return OllamaTailorModel(cv_chat, letter_chat or FakeChat(), base_url=BASE_URL, model=MODEL)


def test_two_structured_calls_use_cv_and_letter_schemas(monkeypatch):
    captured = []

    def no_network(*args, **kwargs):
        raise AssertionError("build_tailor_chats no debe contactar con Ollama")

    monkeypatch.setattr(ollama_tailor.httpx, "get", no_network)
    monkeypatch.setattr(ollama_tailor.httpx, "post", no_network, raising=False)

    def spy(self, schema, **kwargs):
        captured.append((self, schema))
        return "structured"

    monkeypatch.setattr(ChatOllama, "with_structured_output", spy)

    chats = build_tailor_chats(MODEL, BASE_URL)

    assert chats == ("structured", "structured")
    assert [schema for _, schema in captured] == [CvResponse, LetterResponse]
    for chat, _ in captured:
        assert chat.model == MODEL
        assert chat.base_url == BASE_URL
        assert chat.reasoning is False
        assert chat.temperature == 0
        assert chat.num_predict == 1500
        assert chat.num_ctx == 6144


def test_build_tailor_chats_returns_runnables():
    cv_chat, letter_chat = build_tailor_chats(MODEL, BASE_URL)

    assert hasattr(cv_chat, "invoke")
    assert hasattr(letter_chat, "invoke")


def test_cv_response_ignores_extra_fields():
    response = CvResponse.model_validate(cv_payload(campo_ajeno="ignorado"))

    assert response.skills == ("skill-backend",)
    assert response.ids == ("proj-alpha", "role-beta")


def test_letter_response_defaults_to_no_ids():
    assert LetterResponse.model_validate({"paragraphs": ("Uno",)}).ids == ()


def test_tailor_cv_maps_the_response_to_a_cv_draft():
    cv_chat = FakeChat(CvResponse.model_validate(cv_payload()))

    draft = model(cv_chat).tailor_cv(OFFER_TEXT, MASTER)

    assert draft == CvDraft(
        "Resumen adaptado",
        ("skill-backend",),
        ("proj-alpha", "role-beta"),
        "análisis de la oferta",
    )
    assert len(cv_chat.calls) == 1


def test_tailor_cv_accepts_a_dict_response():
    cv_chat = FakeChat(cv_payload())

    assert model(cv_chat).tailor_cv(OFFER_TEXT, MASTER).summary == "Resumen adaptado"


def test_letter_call_reuses_the_cv_selection_without_recalculating():
    cv_chat = FakeChat(CvResponse.model_validate(cv_payload()))
    letter_chat = FakeChat(LetterResponse.model_validate(letter_payload()))
    tailor = model(cv_chat, letter_chat)

    draft = tailor.tailor_cv(OFFER_TEXT, MASTER)
    letter = tailor.tailor_letter(OFFER_TEXT, MASTER, draft)

    assert letter == LetterDraft(("Apertura", "Relevancia", "Motivación"), ("proj-alpha",))
    assert len(cv_chat.calls) == 1
    assert len(letter_chat.calls) == 1
    prompt = "\n".join(content for _, content in letter_chat.calls[0])
    assert "## Selección ya calculada (no la recalcula)" in prompt
    assert "análisis de la oferta" in prompt
    assert "Resumen adaptado" in prompt
    assert "skill-backend" in prompt
    assert "proj-alpha" in prompt
    assert "role-beta" in prompt
    assert "Los ids que devuelvas deben estar entre los" in prompt
    assert "no resumas tu trayectoria general" in prompt


def test_system_prompt_forbids_invented_content_and_template_markup():
    cv_chat = FakeChat(CvResponse.model_validate(cv_payload()))
    model(cv_chat).tailor_cv(OFFER_TEXT, MASTER)

    system, human = cv_chat.calls[0][0][1], cv_chat.calls[0][1][1]
    assert "no inventes experiencia" in system
    assert "No escribas LaTeX ni Markdown de plantilla" in system
    assert "mantén la terminología" in system
    assert "sin superlativos" in system
    assert "production-grade" in system
    assert OFFER_TEXT in human
    assert "skill-backend" in human
    assert "role-beta" in human


def test_invalid_schema_raises_invalid_tailor_response():
    cv_chat = FakeChat({"analysis": "x", "summary": "y"})

    with pytest.raises(InvalidTailorResponseError) as info:
        model(cv_chat).tailor_cv(OFFER_TEXT, MASTER)

    assert (info.value.kind, info.value.code) == ("UNEXPECTED", "INVALID_TAILOR_RESPONSE")
    assert {detail.field for detail in info.value.details} == {"skills", "ids"}
    assert isinstance(info.value.__cause__, ValidationError)


def test_invalid_letter_schema_raises_invalid_tailor_response():
    draft = CvDraft("Resumen", ("skill-backend",), ("proj-alpha",))
    letter_chat = FakeChat({"ids": ["proj-alpha"]})

    with pytest.raises(InvalidTailorResponseError) as info:
        model(FakeChat(), letter_chat).tailor_letter(OFFER_TEXT, MASTER, draft)

    assert any(detail.field == "paragraphs" for detail in info.value.details)
    assert isinstance(info.value.__cause__, ValidationError)


def test_validation_error_from_chat_is_chained():
    with pytest.raises(ValidationError) as caught:
        CvResponse.model_validate({})

    with pytest.raises(InvalidTailorResponseError) as info:
        model(FakeChat(error=caught.value)).tailor_cv(OFFER_TEXT, MASTER)

    assert info.value.__cause__ is caught.value
    assert {detail.field for detail in info.value.details} == {
        "analysis",
        "summary",
        "skills",
        "ids",
    }


def test_output_parser_error_raises_invalid_tailor_response():
    error = OutputParserException("no es JSON")

    with pytest.raises(InvalidTailorResponseError) as info:
        model(FakeChat(error=error)).tailor_cv(OFFER_TEXT, MASTER)

    assert info.value.__cause__ is error
    assert info.value.details[0].field is None


@pytest.mark.parametrize(
    "error",
    [
        httpx.ConnectError("sin conexión"),
        ConnectionError("rechazada"),
        OSError("red caída"),
        ollama_tailor.ollama.ResponseError("model not found", 404),
    ],
)
def test_connection_error_raises_scorer_unavailable(error):
    with pytest.raises(ScorerUnavailableError) as info:
        model(FakeChat(error=error)).tailor_cv(OFFER_TEXT, MASTER)

    assert info.value.code == "SCORER_UNAVAILABLE"
    assert info.value.base_url == BASE_URL
    assert info.value.model == MODEL
    assert {detail.field for detail in info.value.details} == {"base_url", "model"}
    assert info.value.__cause__ is error


def test_connection_error_in_letter_call_raises_scorer_unavailable():
    error = httpx.ConnectError("sin conexión")
    draft = CvDraft("Resumen", ("skill-backend",), ("proj-alpha",))

    with pytest.raises(ScorerUnavailableError) as info:
        model(FakeChat(), FakeChat(error=error)).tailor_letter(OFFER_TEXT, MASTER, draft)

    assert info.value.__cause__ is error


def test_repr_shows_model_and_url():
    shown = repr(model(FakeChat()))

    assert MODEL in shown
    assert BASE_URL in shown
