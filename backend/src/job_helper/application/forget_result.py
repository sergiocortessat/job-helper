"""Resultado de olvidar los datos viejos."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

StoreName = Literal["offers", "memory", "shortlists", "runs", "tailored"]


@dataclass(frozen=True)
class ForgetCount:
    """Recuento de un almacén."""

    affected: int
    unreadable: int = 0


@dataclass(frozen=True)
class StoreForget:
    """Resultado de un almacén: su recuento o el fallo que tuvo."""

    store: StoreName
    count: ForgetCount | None
    error_code: str | None = None
    error_message: str | None = None


@dataclass(frozen=True)
class ForgetResult:
    """Resultado de olvidar lo anterior al corte, por almacén y en orden fijo."""

    cutoff: datetime
    dry_run: bool
    stores: tuple[StoreForget, ...]

    @property
    def failed(self) -> tuple[StoreForget, ...]:
        """Los almacenes que fallaron."""
        return tuple(item for item in self.stores if item.count is None)
