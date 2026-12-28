"""Proveedor de modelos de la API de Claude (implementa `ModelProvider`)."""

from collections.abc import Mapping
from typing import Any

import anthropic
from langchain_anthropic import ChatAnthropic
from langchain_core.exceptions import ModelRefusalError, OutputParserException
from langchain_core.runnables import Runnable
from pydantic import BaseModel, SecretStr, ValidationError

from job_helper.infrastructure.model_provider import FailureKind

# Destino fijo: ninguna variable de entorno (`ANTHROPIC_BASE_URL`...) lo cambia.
_BASE_URL = "https://api.anthropic.com"
_DEFAULT_MODEL = "claude-haiku-5-5"
_KEY_VAR = "ANTHROPIC_API_KEY"
_KEY_PLACEHOLDER = "<your-api-key>"
_CHECK_TIMEOUT_SECONDS = 10.0
_CHAT_TIMEOUT_SECONDS = 120.0
# El razonamiento del modelo cuenta contra `max_tokens`: margen sobre la respuesta pedida.
_REASONING_TOKENS = 4096


class ClaudeProvider:
    """Modelo de Claude servido por la API de Anthropic."""

    base_url = _BASE_URL
    data_recipient: str | None = "Anthropic (API de Claude)"

    def __init__(self, api_key: SecretStr, model: str) -> None:
        self._api_key = api_key
        self.model = model

    @classmethod
    def from_env(cls, environ: Mapping[str, str]) -> "ClaudeProvider":
        """Lee `ANTHROPIC_API_KEY` y `CLAUDE_MODEL`. No lanza si falta la clave."""
        key = environ.get(_KEY_VAR, "").strip()
        return cls(
            SecretStr("" if key == _KEY_PLACEHOLDER else key),
            environ.get("CLAUDE_MODEL") or _DEFAULT_MODEL,
        )

    def build_structured_chat(
        self, schema: type[BaseModel], *, max_tokens: int, context_tokens: int | None = None
    ) -> Runnable[Any, Any]:
        """Crea el chat de Claude con salida estructurada. No contacta con la API.

        `context_tokens` no se usa: la ventana de contexto la fija el modelo.
        """
        chat = ChatAnthropic(
            model=self.model,
            api_key=self._api_key,
            base_url=self.base_url,
            anthropic_proxy=None,
            effort="low",
            max_tokens=max_tokens + _REASONING_TOKENS,
            timeout=_CHAT_TIMEOUT_SECONDS,
        )
        return chat.with_structured_output(schema, method="json_schema")

    def check(self) -> str | None:
        """Consulta el modelo en la API, sin generar texto. El motivo nunca lleva la clave."""
        key = self._api_key.get_secret_value()
        if not key:
            return f"falta {_KEY_VAR} en .env"
        try:
            client = anthropic.Anthropic(
                api_key=key, base_url=self.base_url, timeout=_CHECK_TIMEOUT_SECONDS
            )
            client.models.retrieve(self.model)
        except anthropic.AuthenticationError:
            return f"la API rechaza la clave de {_KEY_VAR}"
        except anthropic.NotFoundError:
            return "el modelo no existe"
        except anthropic.APIConnectionError:
            return "la API no responde"
        except anthropic.APIStatusError as error:
            return f"la API responde con el error {error.status_code}"
        except anthropic.APIError:
            return "la API responde con un error"
        return None

    def release(self) -> None:
        """No hay nada que liberar: el modelo no corre en esta máquina."""

    def classify_error(self, error: Exception) -> FailureKind | None:
        if isinstance(error, (OutputParserException, ValidationError, ModelRefusalError)):
            return "invalid_response"
        if isinstance(error, anthropic.APIError):
            return "unavailable"
        return None

    def __repr__(self) -> str:
        return f"ClaudeProvider(model={self.model!r}, base_url={self.base_url!r})"
