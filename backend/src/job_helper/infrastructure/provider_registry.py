"""Registro de proveedores de modelos y elección según `MODEL_PROVIDER`."""

from collections.abc import Callable, Mapping

from job_helper.infrastructure.claude_provider import ClaudeProvider
from job_helper.infrastructure.model_provider import ModelProvider
from job_helper.infrastructure.ollama_provider import OllamaProvider
from job_helper.shared.errors import UnknownModelProviderError

_PROVIDER_VAR = "MODEL_PROVIDER"
_DEFAULT_PROVIDER = "ollama"

PROVIDERS: dict[str, Callable[[Mapping[str, str]], ModelProvider]] = {
    "ollama": OllamaProvider.from_env,
    "claude": ClaudeProvider.from_env,
}


def create_provider(environ: Mapping[str, str]) -> ModelProvider:
    """Crea el proveedor elegido. Lanza `UnknownModelProviderError` si no está registrado."""
    name = environ.get(_PROVIDER_VAR) or _DEFAULT_PROVIDER
    factory = PROVIDERS.get(name)
    if factory is None:
        raise UnknownModelProviderError(name, tuple(PROVIDERS))
    return factory(environ)
