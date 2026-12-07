"""Almacén del estado de cada oferta sobre el `SqliteStore` de LangGraph."""

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from langgraph.store.sqlite import SqliteStore

from job_helper.domain.models import OfferRecord, OfferState

NAMESPACE = ("offer_state",)
_PAGE_SIZE = 100


class OfferStateStoreAdapter:
    """Implementa `OfferStateStore` (y `SeenStore`) con una oferta por clave `job_id`."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self._path, check_same_thread=False, isolation_level=None)
        self._conn = conn
        self._store = SqliteStore(conn)
        self._store.setup()

    def close(self) -> None:
        """Cierra la conexión SQLite."""
        self._conn.close()

    def is_seen(self, job_id: str) -> bool:
        """Indica si la oferta tiene estado, sea cual sea."""
        return self._store.get(NAMESPACE, job_id) is not None

    def get(self, job_id: str) -> OfferRecord | None:
        """Devuelve la oferta guardada, o `None` si no hay estado."""
        item = self._store.get(NAMESPACE, job_id)
        return None if item is None else _from_value(job_id, item.value)

    def record(
        self,
        job_id: str,
        *,
        score: float | None,
        excluded_rule: str | None,
        seen_at: datetime,
        title: str | None = None,
        company: str | None = None,
        url: str | None = None,
    ) -> None:
        """Registra la oferta; si ya existía conserva `first_seen`, `marked_at` y lo ya conocido."""
        previous = self.get(job_id)
        state: OfferState = (
            "scored" if score is not None else "discarded" if excluded_rule is not None else "seen"
        )
        record = OfferRecord(
            job_id=job_id,
            state=state,
            first_seen=previous.first_seen if previous else seen_at,
            marked_at=previous.marked_at if previous else None,
            score=score,
            excluded_rule=excluded_rule,
            title=title or (previous.title if previous else None),
            company=company or (previous.company if previous else None),
            url=url or (previous.url if previous else None),
        )
        self._put(record)

    def mark(self, job_id: str, state: OfferState, marked_at: datetime) -> OfferRecord:
        """Guarda el estado y `marked_at` y conserva el resto; si no existe, la crea."""
        previous = self.get(job_id)
        if previous is None:
            record = OfferRecord(
                job_id=job_id, state=state, first_seen=marked_at, marked_at=marked_at
            )
        else:
            record = previous.model_copy(update={"state": state, "marked_at": marked_at})
        self._put(record)
        return record

    def reopen(self, job_id: str) -> bool:
        """Borra la oferta. Devuelve `True` si había algo que borrar."""
        if self._store.get(NAMESPACE, job_id) is None:
            return False
        self._store.delete(NAMESPACE, job_id)
        return True

    def list_offers(self, state: OfferState | None = None) -> list[OfferRecord]:
        """Todas las ofertas, o las de un estado, la más reciente primero."""
        records: list[OfferRecord] = []
        offset = 0
        while True:
            page = self._store.search(NAMESPACE, limit=_PAGE_SIZE, offset=offset)
            records.extend(_from_value(item.key, item.value) for item in page)
            if len(page) < _PAGE_SIZE:
                break
            offset += _PAGE_SIZE
        if state is not None:
            records = [r for r in records if r.state == state]
        return sorted(records, key=lambda r: r.marked_at or r.first_seen, reverse=True)

    def _put(self, record: OfferRecord) -> None:
        self._store.put(NAMESPACE, record.job_id, _to_value(record))


def _to_value(record: OfferRecord) -> dict[str, Any]:
    value = record.model_dump(mode="json", exclude={"job_id"})
    return value


def _from_value(job_id: str, value: dict[str, Any]) -> OfferRecord:
    return OfferRecord.model_validate({**value, "job_id": job_id})
