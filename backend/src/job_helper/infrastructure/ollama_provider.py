"""Proveedor de modelos de Ollama (implementa `ModelProvider`)."""

from collections.abc import Mapping
from typing import Any

import httpx
import ollama
from langchain_core.exceptions import OutputParserException
from langchain_core.runnables import Runnable
from langchain_ollama import ChatOllama
from pydantic import BaseModel, ValidationError

from job_helper.infrastructure.model_provider import FailureKind

_DEFAULT_BASE_URL = "http://127.0.0.1:11434"
_DEFAULT_MODEL = "qwen3.5:9b"
_TAGS_TIMEOUT_SECONDS = 5.0


def check_ollama(base_url: str, model: str) -> str | None:
    """Devuelve el motivo si Ollama no responde o no tiene el modelo, o `None` si todo va bien."""
    url = f"{base_url.rstrip('/')}/api/tags"
    try:
        response = httpx.get(url, timeout=_TAGS_TIMEOUT_SECONDS)
        response.raise_for_status()
        names = {_with_tag(str(item["name"])) for item in response.json().get("models", [])}
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
        return f"Ollama no responde: {error}"
    if _with_tag(model) not in names:
        return "el modelo no está descargado"
    return None


def release_ollama(base_url: str, model: str) -> None:
    """Pide a Ollama que saque el modelo de memoria ya (`keep_alive: 0`).

    Sin esto, Ollama lo mantiene cargado unos minutos tras la última llamada. Si Ollama
    no responde, no hace nada: el modelo se libera solo al acabar ese plazo.
    """
    url = f"{base_url.rstrip('/')}/api/generate"
    try:
        httpx.post(url, json={"model": model, "keep_alive": 0}, timeout=_TAGS_TIMEOUT_SECONDS)
    except httpx.HTTPError:
        return


def _with_tag(name: str) -> str:
    return name if ":" in name else f"{name}:latest"


class OllamaProvider:
    """Modelo servido por Ollama en `base_url`."""

    data_recipient: str | None = None

    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url
        self.model = model

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "OllamaProvider":
        """Lee `OLLAMA_BASE_URL` y `OLLAMA_MODEL`; vacías o ausentes, sus valores por defecto."""
        return cls(
            environ.get("OLLAMA_BASE_URL") or _DEFAULT_BASE_URL,
            environ.get("OLLAMA_MODEL") or _DEFAULT_MODEL,
        )

    def build_structured_chat(
        self, schema: type[BaseModel], *, max_tokens: int, context_tokens: int | None = None
    ) -> Runnable[Any, Any]:
        """Crea el chat de Ollama con salida estructurada. No contacta con Ollama."""
        context = {} if context_tokens is None else {"num_ctx": context_tokens}
        chat = ChatOllama(
            model=self.model,
            base_url=self.base_url,
            reasoning=False,
            temperature=0,
            num_predict=max_tokens,
            **context,
        )
        return chat.with_structured_output(schema)

    def check(self) -> str | None:
        return check_ollama(self.base_url, self.model)

    def release(self) -> None:
        release_ollama(self.base_url, self.model)

    def classify_error(self, error: Exception) -> FailureKind | None:
        if isinstance(error, (OutputParserException, ValidationError)):
            return "invalid_response"
        if isinstance(error, (httpx.HTTPError, ollama.ResponseError, ConnectionError, OSError)):
            return "unavailable"
        return None

    def __repr__(self) -> str:
        return f"OllamaProvider(model={self.model!r}, base_url={self.base_url!r})"
