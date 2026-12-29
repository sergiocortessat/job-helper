"""Resultado de adaptar los documentos."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class TailorResult:
    """Ficheros escritos o conservados, día de generación y aviso de trazas apagadas."""

    files: tuple[str, ...]
    generated_on: date
    tracing_disabled: bool = False
