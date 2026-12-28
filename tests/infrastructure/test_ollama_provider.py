import httpx
import pytest
from langchain_ollama import ChatOllama

from job_helper.infrastructure import ollama_provider
from job_helper.infrastructure.model_scorer import ScoreResponse
from job_helper.infrastructure.model_tailor import CvResponse, LetterResponse
from job_helper.infrastructure.ollama_provider import (
    OllamaProvider,
    check_ollama,
    release_ollama,
)

BASE_URL = "http://localhost:11434"
MODEL = "qwen3:8b"


def build_chat():
    return OllamaProvider(BASE_URL, MODEL).build_structured_chat(ScoreResponse, max_tokens=1500)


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
    monkeypatch.setattr(ollama_provider.httpx, "get", fake.get)
    return fake


def test_check_ollama_passes_when_model_listed(monkeypatch):
    fake = use(monkeypatch, FakeTags({"models": [{"name": MODEL}]}))

    assert check_ollama(BASE_URL, MODEL) is None

    assert fake.urls == [f"{BASE_URL}/api/tags"]


def test_check_ollama_ignores_trailing_slash(monkeypatch):
    fake = use(monkeypatch, FakeTags({"models": [{"name": MODEL}]}))

    assert check_ollama(BASE_URL + "/", MODEL) is None

    assert fake.urls == [f"{BASE_URL}/api/tags"]


def test_check_ollama_untagged_model_means_latest(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "llama3:latest"}]}))

    assert check_ollama(BASE_URL, "llama3") is None


def test_check_ollama_untagged_listing_means_latest(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "llama3"}]}))

    assert check_ollama(BASE_URL, "llama3:latest") is None


def test_check_ollama_other_tag_is_missing(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "llama3:8b"}]}))

    assert check_ollama(BASE_URL, "llama3") == "el modelo no está descargado"


def test_check_ollama_missing_model(monkeypatch):
    use(monkeypatch, FakeTags({"models": [{"name": "otro:1b"}]}))

    assert check_ollama(BASE_URL, MODEL) == "el modelo no está descargado"


def test_check_ollama_empty_listing(monkeypatch):
    use(monkeypatch, FakeTags({"models": []}))

    assert check_ollama(BASE_URL, MODEL) == "el modelo no está descargado"


def test_check_ollama_connection_failure(monkeypatch):
    use(monkeypatch, FakeTags(error=httpx.ConnectError("sin conexión")))

    assert check_ollama(BASE_URL, MODEL) == "Ollama no responde: sin conexión"


def test_check_ollama_http_error_status(monkeypatch):
    use(monkeypatch, FakeTags({"error": "boom"}, status=500))

    reason = check_ollama(BASE_URL, MODEL)

    assert reason is not None
    assert reason.startswith("Ollama no responde: ")


@pytest.mark.parametrize("body", [["no", "es", "objeto"], {"models": [{"sin": "nombre"}]}])
def test_check_ollama_malformed_body(monkeypatch, body):
    use(monkeypatch, FakeTags(body))

    reason = check_ollama(BASE_URL, MODEL)

    assert reason is not None
    assert reason.startswith("Ollama no responde: ")


def test_build_structured_chat_configures_chat_without_contacting(monkeypatch):
    captured = {}

    def no_network(*args, **kwargs):
        raise AssertionError("build_structured_chat no debe contactar con Ollama")

    monkeypatch.setattr(ollama_provider.httpx, "get", no_network)
    monkeypatch.setattr(ollama_provider.httpx, "post", no_network, raising=False)

    def spy(self, schema, **kwargs):
        captured["chat"] = self
        captured["schema"] = schema
        return "structured"

    monkeypatch.setattr(ChatOllama, "with_structured_output", spy)

    result = build_chat()

    chat = captured["chat"]
    assert result == "structured"
    assert chat.model == MODEL
    assert chat.base_url == BASE_URL
    assert chat.reasoning is False
    assert chat.temperature == 0
    assert captured["schema"] is ScoreResponse


def test_build_structured_chat_sets_num_ctx_only_when_given(monkeypatch):
    captured = []

    def spy(self, schema, **kwargs):
        captured.append((self, schema))
        return "structured"

    monkeypatch.setattr(ChatOllama, "with_structured_output", spy)
    provider = OllamaProvider(BASE_URL, MODEL)

    for schema in (CvResponse, LetterResponse):
        provider.build_structured_chat(schema, max_tokens=1500, context_tokens=6144)
    build_chat()

    assert [schema for _, schema in captured] == [CvResponse, LetterResponse, ScoreResponse]
    for chat, _ in captured[:2]:
        assert chat.model == MODEL
        assert chat.base_url == BASE_URL
        assert chat.reasoning is False
        assert chat.temperature == 0
        assert chat.num_predict == 1500
        assert chat.num_ctx == 6144
    assert captured[2][0].num_ctx is None


def test_build_structured_chat_returns_runnable():
    assert hasattr(build_chat(), "invoke")


def test_build_structured_chat_sets_num_predict(monkeypatch):
    captured = {}

    def spy(self, schema, **kwargs):
        captured["chat"] = self
        return "structured"

    monkeypatch.setattr(ChatOllama, "with_structured_output", spy)

    build_chat()

    assert captured["chat"].num_predict == 1500


def test_release_ollama_unloads_with_keep_alive_zero(monkeypatch):
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs["json"]))
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(ollama_provider.httpx, "post", fake_post)

    release_ollama(BASE_URL + "/", MODEL)

    assert calls == [(f"{BASE_URL}/api/generate", {"model": MODEL, "keep_alive": 0})]


def test_release_ollama_ignores_unreachable_server(monkeypatch):
    def fake_post(url, **kwargs):
        raise httpx.ConnectError("rechazada")

    monkeypatch.setattr(ollama_provider.httpx, "post", fake_post)

    release_ollama(BASE_URL, MODEL)


def test_classify_error_leaves_other_errors_unclassified():
    assert OllamaProvider(BASE_URL, MODEL).classify_error(RuntimeError("otro")) is None


@pytest.mark.parametrize("environ", [{}, {"OLLAMA_BASE_URL": "", "OLLAMA_MODEL": ""}])
def test_from_env_defaults(environ):
    provider = OllamaProvider.from_env(environ)

    assert (provider.base_url, provider.model) == ("http://127.0.0.1:11434", "qwen3.5:9b")
