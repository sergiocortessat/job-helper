"""Contrato que cumple cada proveedor de modelos."""

from typing import Any, Literal, Protocol

from langchain_core.runnables import Runnable
from pydantic import BaseModel

FailureKind = Literal["unavailable", "invalid_response"]


class ModelProvider(Protocol):
    """Proveedor del modelo que puntúa y adapta."""

    model: str
    base_url: str
    # A quién se envían los datos si el proveedor es remoto; `None` si es local.
    data_recipient: str | None

    def build_structured_chat(
        self, schema: type[BaseModel], *, max_tokens: int, context_tokens: int | None = None
    ) -> Runnable[Any, Any]:
        """Crea un chat cuya salida cumple `schema`. No contacta con el proveedor."""
        ...

    def check(self) -> str | None:
        """Devuelve el motivo si el modelo no está disponible, o `None`."""
        ...

    def release(self) -> None:
        """Libera los recursos del modelo. No lanza si el proveedor no responde."""
        ...

    def classify_error(self, error: Exception) -> FailureKind | None:
        """Clasifica un error de la llamada; `None` si no es de ninguna clase conocida."""
        ...
