from pathlib import Path

import httpx
import ollama
import pytest
from langchain_core.exceptions import OutputParserException
from pydantic import ValidationError

from job_helper.domain.documents.drafts import CvDraft, LetterDraft
from job_helper.domain.documents.master import parse_master
from job_helper.infrastructure.model_tailor import CvResponse, LetterResponse, ModelTailor
from job_helper.infrastructure.ollama_provider import OllamaProvider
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


class FakeProvider(OllamaProvider):
    """Proveedor de Ollama que entrega un chat falso por esquema y anota las peticiones."""

    def __init__(self, cv_chat, letter_chat):
        super().__init__(BASE_URL, MODEL)
        self.chats = {CvResponse: cv_chat, LetterResponse: letter_chat}
        self.requests = []

    def build_structured_chat(self, schema, *, max_tokens, context_tokens=None):
        self.requests.append((schema, max_tokens, context_tokens))
        return self.chats[schema]


def model(cv_chat, letter_chat=None):
    return ModelTailor(FakeProvider(cv_chat, letter_chat or FakeChat()))


def test_two_structured_calls_use_cv_and_letter_schemas():
    provider = FakeProvider(FakeChat(), FakeChat())

    ModelTailor(provider)

    assert provider.requests == [(CvResponse, 1500, 6144), (LetterResponse, 1500, 6144)]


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
    assert "## Selection already made (do not recompute it)" in prompt
    assert "análisis de la oferta" in prompt
    assert "Resumen adaptado" in prompt
    assert "skill-backend" in prompt
    assert "proj-alpha" in prompt
    assert "role-beta" in prompt
    assert "The ids you return must be among the selected" in prompt
    assert "do not summarize their whole career" in prompt


def test_system_prompt_forbids_invented_content_and_template_markup():
    cv_chat = FakeChat(CvResponse.model_validate(cv_payload()))
    model(cv_chat).tailor_cv(OFFER_TEXT, MASTER)

    system, human = cv_chat.calls[0][0][1], cv_chat.calls[0][1][1]
    assert "do not invent experience" in system
    assert "Do not write LaTeX, template Markdown" in system
    assert "keep technical terminology" in system
    assert "Avoid superlatives" in system
    assert "production-grade" in system
    assert OFFER_TEXT in human
    assert "skill-backend" in human
    assert "role-beta" in human


def cv_messages(offer_text=OFFER_TEXT):
    cv_chat = FakeChat(CvResponse.model_validate(cv_payload()))
    model(cv_chat).tailor_cv(offer_text, MASTER)
    return cv_chat.calls[0][0][1], cv_chat.calls[0][1][1]


def letter_messages():
    letter_chat = FakeChat(LetterResponse.model_validate(letter_payload()))
    draft = CvDraft("Summary", ("skill-backend",), ("proj-alpha",))
    model(FakeChat(), letter_chat).tailor_letter(OFFER_TEXT, MASTER, draft)
    return letter_chat.calls[0][0][1], letter_chat.calls[0][1][1]


def test_prompts_ask_for_english_whatever_the_offer_language():
    system, human = cv_messages()
    _, letter = letter_messages()

    assert "Always write in English, even when the offer" in system
    assert "sentences in English" in human
    assert "three paragraphs in English" in letter


def test_cv_prompt_asks_for_a_short_summary_about_the_person():
    _, human = cv_messages()

    assert "3 or 4 sentences" in human
    assert "describe the person" in human
    assert "using only facts from the master CV" in human
    assert "Do not describe the offer" in human
    assert "do not copy sentences from the offer" in human


def test_cv_prompt_asks_to_prioritize_instead_of_returning_everything():
    _, human = cv_messages()

    assert "do not return everything" in human
    assert "Choose individual bullet ids" in human
    assert "includes all of its bullets" in human


def test_cv_prompt_limits_projects_and_bullets_and_keeps_every_job():
    _, human = cv_messages()

    assert "at most 3 projects, with at most 3 bullets each" in human
    assert "Keep every job of the master CV, with at most 4 bullets each" in human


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
        ollama.ResponseError("model not found", 404),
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


def test_unclassified_error_propagates_unchanged():
    error = RuntimeError("fallo no previsto")

    with pytest.raises(RuntimeError) as info:
        model(FakeChat(error=error)).tailor_cv(OFFER_TEXT, MASTER)

    assert info.value is error


def test_master_sent_to_the_model_has_no_name_or_contact_header():
    cv_system, cv_user = cv_messages()
    letter_system, letter_user = letter_messages()
    sent = "\n".join([cv_system, cv_user, letter_system, letter_user])

    assert MASTER.name
    assert MASTER.name not in sent
    for value in MASTER.contact.values():
        assert value not in sent
