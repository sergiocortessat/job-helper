"""Memoria semántica local de ofertas puntuadas sobre Mem0 (Qdrant en fichero y Ollama)."""

import logging
import os
import sqlite3
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, cast

from job_helper.application.forget_result import ForgetCount
from job_helper.application.offer_results import RelatedOffer
from job_helper.domain.models import JobPosting, OfferState
from job_helper.shared.dates import is_before, parse_moment
from job_helper.shared.errors import SemanticMemoryError

EMBEDDING_MODEL = "nomic-embed-text"
EMBEDDING_DIMS = 768
USER_ID = "job-helper"
MAX_DESCRIPTION_CHARS = 2000
_COLLECTION = "job_offers"
_FETCH_LIMIT = 100
_FORGET_FETCH_LIMIT = 10_000
logger = logging.getLogger(__name__)


class Mem0SemanticMemory:
    """Implementa `SemanticMemory` con una oferta por memoria de Mem0, sin llamar a ningún LLM."""

    def __init__(
        self,
        data_dir: str | os.PathLike[str],
        ollama_base_url: str,
        llm_model: str,
        client_factory: Callable[[], Any] | None = None,
    ) -> None:
        self._data_dir = Path(data_dir)
        self._ollama_base_url = ollama_base_url
        self._llm_model = llm_model
        self._client_factory = client_factory
        self._client: Any = None

    def add(self, posting: JobPosting, state: OfferState, saved_at: datetime) -> None:
        """Guarda título, empresa y descripción recortada, con `job_id`, `state` y `saved_at`."""
        metadata = {"job_id": posting.job_id, "state": state, "saved_at": saved_at.isoformat()}
        try:
            self._get_client().add(
                _offer_text(posting), user_id=USER_ID, metadata=metadata, infer=False
            )
        except Exception as error:
            raise _memory_error(error) from error

    def similar(
        self,
        posting: JobPosting,
        *,
        states: Sequence[OfferState],
        limit: int,
        threshold: float,
    ) -> list[RelatedOffer]:
        """Hasta `limit` ofertas de esos `states`, tal como las da Mem0, sin quitar ni ordenar."""
        filters = {"user_id": USER_ID, "state": {"in": list(states)}}
        try:
            response = self._get_client().search(
                _offer_text(posting), top_k=limit, filters=filters, threshold=threshold
            )
            return [_to_related(item) for item in response.get("results", [])]
        except Exception as error:
            raise _memory_error(error) from error

    def similar_to(self, job_id: str, *, limit: int) -> list[RelatedOffer] | None:
        """Busca con el texto guardado de la oferta, sin umbral ni filtro de estado."""
        try:
            own = self._find_items(job_id)
            if not own:
                return None
            # Mem0 aplica un umbral por defecto: `threshold=0.0` lo quita.
            response = self._get_client().search(
                str(own[0].get("memory", "")),
                top_k=limit + len(own),
                filters={"user_id": USER_ID},
                threshold=0.0,
            )
            found = [_to_related(item) for item in response.get("results", [])]
        except Exception as error:
            raise _memory_error(error) from error
        others = [offer for offer in found if offer.job_id != job_id]
        others.sort(key=lambda offer: offer.score, reverse=True)
        return others[:limit]

    def load_text(self, job_id: str) -> str | None:
        """El recorte guardado (título, empresa y `description[:2000]`) o `None`.

        Reutiliza la lectura por filtros: no calcula embeddings ni abre sesión.
        """
        try:
            own = self._find_items(job_id)
        except Exception as error:
            raise _memory_error(error) from error
        if not own:
            return None
        return str(own[0].get("memory", ""))

    def set_state(self, job_id: str, state: OfferState) -> bool:
        """Cambia el `state` con `update` de Mem0, que conserva el texto y el `saved_at`."""
        try:
            memory_ids = self._find_ids(job_id)
            for memory_id in memory_ids:
                self._get_client().update(memory_id, metadata={"state": state})
        except Exception as error:
            raise _memory_error(error) from error
        return bool(memory_ids)

    def remove(self, job_id: str) -> bool:
        """Borra la oferta por su `job_id`."""
        try:
            memory_ids = self._find_ids(job_id)
            for memory_id in memory_ids:
                self._get_client().delete(memory_id)
        except Exception as error:
            raise _memory_error(error) from error
        return bool(memory_ids)

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta las memorias con `saved_at` anterior a `cutoff` y, si `dry_run` es `False`,
        las borra por id y purga sus filas del historial de Mem0.
        """
        try:
            items = self._read_all_for_forget()
        except Exception as error:
            raise _memory_error(error) from error
        if len(items) >= _FORGET_FETCH_LIMIT:
            raise SemanticMemoryError(
                f"La memoria tiene {_FORGET_FETCH_LIMIT} entradas o más: no se puede olvidar"
            )
        old_ids: list[str] = []
        unreadable = 0
        for item in items:
            saved_at = parse_moment((item.get("metadata") or {}).get("saved_at"))
            if saved_at is None:
                unreadable += 1
            elif is_before(saved_at, cutoff):
                old_ids.append(item["id"])
        if dry_run:
            return ForgetCount(affected=len(old_ids), unreadable=unreadable)
        deleted: list[str] = []
        try:
            for memory_id in old_ids:
                self._get_client().delete(memory_id)
                deleted.append(memory_id)
        except Exception as error:
            raise _memory_error(error) from error
        finally:
            self._purge_history(deleted)
        return ForgetCount(affected=len(deleted), unreadable=unreadable)

    def close(self) -> None:
        """Cierra Qdrant y el historial de Mem0. Es idempotente y no propaga fallos."""
        client, self._client = self._client, None
        if client is None:
            return
        vector_client = getattr(getattr(client, "vector_store", None), "client", None)
        for release in (getattr(vector_client, "close", None), getattr(client, "close", None)):
            if release is None:
                continue
            try:
                release()
            except Exception:
                logger.debug("No se pudo cerrar un recurso de la memoria semántica", exc_info=True)

    def _read_all_for_forget(self) -> list[dict[str, Any]]:
        response = self._get_client().get_all(
            filters={"user_id": USER_ID}, top_k=_FORGET_FETCH_LIMIT
        )
        return list(response.get("results", []))

    def _purge_history(self, memory_ids: list[str]) -> None:
        """Borra las filas de esas memorias del historial de Mem0; sin `history.db`, nada."""
        history = self._data_dir / "history.db"
        if not memory_ids or not history.is_file():
            return
        try:
            connection = sqlite3.connect(history)
            try:
                with connection:
                    connection.executemany(
                        "DELETE FROM history WHERE memory_id = ?",
                        [(memory_id,) for memory_id in memory_ids],
                    )
            finally:
                connection.close()
        except sqlite3.Error as error:
            raise _memory_error(error) from error

    def _find_ids(self, job_id: str) -> list[str]:
        return [item["id"] for item in self._find_items(job_id)]

    def _find_items(self, job_id: str) -> list[dict[str, Any]]:
        response = self._get_client().get_all(
            filters={"user_id": USER_ID, "job_id": job_id}, top_k=_FETCH_LIMIT
        )
        return list(response.get("results", []))

    def _get_client(self) -> Any:
        if self._client is None:
            self._client = (self._client_factory or self._create_client)()
        return self._client

    def _create_client(self) -> Any:
        # Mem0 lee estas variables al importarse: han de fijarse antes del import.
        os.environ["MEM0_TELEMETRY"] = "False"
        os.environ["MEM0_DIR"] = str(self._data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        # Los avisos de spaCy y fastembed salen por loggers `mem0.*`: solo se dejan los errores.
        logging.getLogger("mem0").setLevel(logging.ERROR)
        from mem0 import Memory

        return Memory.from_config(
            {
                "vector_store": {
                    "provider": "qdrant",
                    "config": {
                        "collection_name": _COLLECTION,
                        "path": str(self._data_dir / "qdrant"),
                        "embedding_model_dims": EMBEDDING_DIMS,
                    },
                },
                "embedder": {
                    "provider": "ollama",
                    "config": {
                        "model": EMBEDDING_MODEL,
                        "ollama_base_url": self._ollama_base_url,
                    },
                },
                "llm": {
                    "provider": "ollama",
                    "config": {
                        "model": self._llm_model,
                        "ollama_base_url": self._ollama_base_url,
                    },
                },
                "history_db_path": str(self._data_dir / "history.db"),
            }
        )


def _offer_text(posting: JobPosting) -> str:
    description = (posting.description or "")[:MAX_DESCRIPTION_CHARS]
    return "\n".join([posting.title, posting.company, description]).rstrip("\n")


def _to_related(item: dict[str, Any]) -> RelatedOffer:
    lines = str(item.get("memory", "")).split("\n")
    metadata = item.get("metadata") or {}
    return RelatedOffer(
        job_id=str(metadata["job_id"]),
        title=lines[0],
        company=lines[1] if len(lines) > 1 else "",
        state=cast(OfferState, metadata["state"]),
        score=float(item["score"]),
    )


def _memory_error(error: Exception) -> SemanticMemoryError:
    return SemanticMemoryError(f"{type(error).__name__}: {error}")
