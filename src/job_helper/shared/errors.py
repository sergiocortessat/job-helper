"""Catálogo de errores del proyecto, con categoría (`kind`) y código (`code`) estables."""

import os
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, ValidationError


class ErrorDetail(BaseModel):
    """Un fallo concreto: el campo afectado, el mensaje y el valor recibido."""

    model_config = ConfigDict(frozen=True)

    field: str | None
    message: str
    value: object | None = None


class JobHelperError(Exception):
    """Base de los errores propios del proyecto."""

    kind: ClassVar[str]
    code: ClassVar[str]

    def __init__(self, message: str, details: list[ErrorDetail] | None = None) -> None:
        self.details: list[ErrorDetail] = list(details or [])
        super().__init__(message)

    def __str__(self) -> str:
        lines = [super().__str__()]
        for detail in self.details:
            field = detail.field if detail.field is not None else "(raíz)"
            lines.append(f"  - {field}: {detail.message}")
        return "\n".join(lines)


class InvalidCriteriaError(JobHelperError):
    """El fichero de criterios no se puede leer o no cumple el esquema."""

    kind: ClassVar[str] = "VALIDATION"
    code: ClassVar[str] = "INVALID_CRITERIA"

    def __init__(self, source: str | os.PathLike[str], details: list[ErrorDetail]) -> None:
        self.source = os.fspath(source)
        super().__init__(f"Criterios no válidos en {self.source}", details)

    @classmethod
    def from_validation_error(
        cls, error: ValidationError, source: str | os.PathLike[str]
    ) -> "InvalidCriteriaError":
        """Crea un detalle por cada error de Pydantic, con el campo como ruta con puntos."""
        details = [
            ErrorDetail(
                field=".".join(str(part) for part in item["loc"]) or None,
                message=item["msg"],
                value=item.get("input"),
            )
            for item in error.errors(include_url=False)
        ]
        return cls(source, details)
