"""Proveedor de Claude: elección, comprobación previa, salida estructurada y errores.

Ningún test llama a la API ni lee `.env`: el cliente y el chat son dobles.
"""

import anthropic
import httpx2
import pytest
from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel, ValidationError

from job_helper.infrastructure import claude_provider
from job_helper.infrastructure.claude_provider import ClaudeProvider

REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
KEY = "sk-ant-prueba-no-real"


class Schema(BaseModel):
    score: int


class FakeChatAnthropic:
    """Anota los argumentos de `ChatAnthropic` y el esquema pedido, sin red."""

    instances: list["FakeChatAnthropic"] = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.structured = None
        FakeChatAnthropic.instances.append(self)

    def with_structured_output(self, schema, **kwargs):
        self.structured = (schema, kwargs)
        return ("runnable", schema, kwargs)


@pytest.fixture
def fake_chat(monkeypatch):
    FakeChatAnthropic.instances = []
    monkeypatch.setattr(claude_provider, "ChatAnthropic", FakeChatAnthropic)
    return FakeChatAnthropic


class FakeModels:
    def __init__(self, error=None):
        self.error = error
        self.requested = []

    def retrieve(self, model):
        self.requested.append(model)
        if self.error is not None:
            raise self.error
        return {"id": model}


@pytest.fixture
def fake_client(monkeypatch):
    """Sustituye el cliente de `anthropic` del módulo; el test fija el error a lanzar."""
    holder = {}

    def make(error=None):
        models = FakeModels(error)
        holder["models"] = models

        class Client:
            def __init__(self, **kwargs):
                holder["kwargs"] = kwargs
                self.models = models

        monkeypatch.setattr(claude_provider.anthropic, "Anthropic", Client)
        return models

    return make, holder


# Escenario 1: elección del proveedor


def test_model_comes_from_claude_model_or_defaults_to_haiku():
    assert ClaudeProvider.from_env({"CLAUDE_MODEL": "claude-otro-5"}).model == "claude-otro-5"
    assert ClaudeProvider.from_env({}).model == "claude-haiku-5-5"
    assert ClaudeProvider.from_env({"CLAUDE_MODEL": ""}).model == "claude-haiku-5-5"


def test_base_url_is_fixed_whatever_the_environment_says():
    provider = ClaudeProvider.from_env({"ANTHROPIC_BASE_URL": "https://otro.invalid"})
    assert provider.base_url == "https://api.anthropic.com"


def test_missing_or_placeholder_key_does_not_raise_at_creation():
    assert ClaudeProvider.from_env({}).check() == "falta ANTHROPIC_API_KEY en .env"
    placeholder = ClaudeProvider.from_env({"ANTHROPIC_API_KEY": "<your-api-key>"})
    assert placeholder.check() == "falta ANTHROPIC_API_KEY en .env"


def test_provider_declares_anthropic_as_recipient():
    assert ClaudeProvider.from_env({}).data_recipient == "Anthropic (API de Claude)"


# Escenario 2: comprobación previa


def test_check_asks_the_api_for_the_model_without_generating(fake_client):
    make, holder = fake_client
    models = make()
    provider = ClaudeProvider.from_env({"ANTHROPIC_API_KEY": KEY, "CLAUDE_MODEL": "claude-x"})

    assert provider.check() is None
    assert models.requested == ["claude-x"]
    assert holder["kwargs"]["base_url"] == "https://api.anthropic.com"


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (
            anthropic.AuthenticationError(
                "nope", response=httpx2.Response(401, request=REQUEST), body=None
            ),
            "la API rechaza la clave de ANTHROPIC_API_KEY",
        ),
        (
            anthropic.NotFoundError(
                "nope", response=httpx2.Response(404, request=REQUEST), body=None
            ),
            "el modelo no existe",
        ),
        (
            anthropic.APIConnectionError(request=REQUEST),
            "la API no responde",
        ),
    ],
)
def test_check_reports_the_reason_without_the_key(fake_client, error, reason):
    make, _ = fake_client
    make(error)
    provider = ClaudeProvider.from_env({"ANTHROPIC_API_KEY": KEY})

    result = provider.check()

    assert result == reason
    assert KEY not in result


def test_check_never_puts_the_key_in_repr_or_reasons():
    provider = ClaudeProvider.from_env({"ANTHROPIC_API_KEY": KEY})
    assert KEY not in repr(provider)
    assert KEY not in repr(provider._api_key)


# Escenario 4: salida estructurada de Claude


def test_structured_chat_uses_json_schema_low_effort_and_explicit_limits(fake_chat):
    provider = ClaudeProvider.from_env({"ANTHROPIC_API_KEY": KEY})

    runnable = provider.build_structured_chat(Schema, max_tokens=1000)

    chat = fake_chat.instances[0]
    assert chat.kwargs["effort"] == "low"
    assert chat.kwargs["max_tokens"] == 1000 + claude_provider._REASONING_TOKENS
    assert chat.kwargs["timeout"] is not None
    assert "temperature" not in chat.kwargs
    assert "thinking" not in chat.kwargs
    assert chat.kwargs["base_url"] == "https://api.anthropic.com"
    assert chat.structured == (Schema, {"method": "json_schema"})
    assert runnable == ("runnable", Schema, {"method": "json_schema"})


def test_building_the_chat_does_not_contact_the_api(fake_client, fake_chat):
    make, _ = fake_client
    models = make()
    ClaudeProvider.from_env({"ANTHROPIC_API_KEY": KEY}).build_structured_chat(Schema, max_tokens=10)
    assert models.requested == []


def test_release_does_nothing_and_does_not_raise():
    assert ClaudeProvider.from_env({}).release() is None


# Escenario 5: errores de la llamada


def test_api_errors_are_unavailable():
    provider = ClaudeProvider.from_env({})
    error = anthropic.RateLimitError(
        "limit", response=httpx2.Response(429, request=REQUEST), body=None
    )
    assert provider.classify_error(error) == "unavailable"
    assert provider.classify_error(anthropic.APIConnectionError(request=REQUEST)) == "unavailable"


def test_invalid_output_and_refusals_are_invalid_response():
    provider = ClaudeProvider.from_env({})
    assert provider.classify_error(OutputParserException("mal formado")) == "invalid_response"
    try:
        Schema.model_validate({"score": "no es un número"})
    except ValidationError as error:
        assert provider.classify_error(error) == "invalid_response"


def test_unknown_errors_stay_unclassified():
    assert ClaudeProvider.from_env({}).classify_error(RuntimeError("otro")) is None
