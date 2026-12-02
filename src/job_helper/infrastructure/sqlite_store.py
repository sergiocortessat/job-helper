"""Almacén SQLite de ofertas ya vistas (implementa `SeenStore`)."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS seen (
    job_id TEXT PRIMARY KEY,
    first_seen TEXT NOT NULL,
    score REAL,
    excluded_rule TEXT
)
"""

_UPSERT = """
INSERT INTO seen (job_id, first_seen, score, excluded_rule)
VALUES (?, ?, ?, ?)
ON CONFLICT(job_id) DO UPDATE SET
    score = excluded.score,
    excluded_rule = excluded.excluded_rule
"""


class SqliteSeenStore:
    """Guarda en un fichero SQLite las ofertas vistas."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.execute(_CREATE_TABLE)

    def _connect(self) -> "closing[sqlite3.Connection]":
        return closing(sqlite3.connect(self._path))

    def is_seen(self, job_id: str) -> bool:
        """Indica si la oferta ya se registró."""
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM seen WHERE job_id = ?", (job_id,)).fetchone()
        return row is not None

    def record(
        self,
        job_id: str,
        *,
        score: float | None,
        excluded_rule: str | None,
        seen_at: datetime,
    ) -> None:
        """Registra la oferta; si ya existía, actualiza score y regla y conserva `first_seen`."""
        with self._connect() as conn:
            with conn:
                conn.execute(_UPSERT, (job_id, seen_at.isoformat(), score, excluded_rule))
