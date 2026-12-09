"""Ficheros de la ejecución: bloqueo del día (`data/run-block`) y registro (`data/runs.jsonl`)."""

import json
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from job_helper.application.forget_result import ForgetCount
from job_helper.application.run_record import RunRecord
from job_helper.shared.dates import is_before, parse_moment
from job_helper.shared.errors import DataStoreError


@dataclass(frozen=True)
class RunBlockInfo:
    """Lo que se pudo leer del bloqueo; `None` en un campo que falta o no se leyó."""

    signal: str | None
    date: str | None


class FileRunBlock:
    """Implementa `RunBlock` con un fichero JSON con la señal y la fecha."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def block(self, signal: str, at: datetime) -> None:
        """Escribe `{"signal", "date"}`; crea la carpeta si no existe."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"signal": signal, "date": at.isoformat()}
        self._path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    def read(self) -> RunBlockInfo | None:
        """`None` si no hay bloqueo; un fichero ilegible o incompleto bloquea con campos `None`."""
        if not self._path.exists():
            return None
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return RunBlockInfo(signal=None, date=None)
        if not isinstance(data, dict):
            return RunBlockInfo(signal=None, date=None)
        signal = data.get("signal")
        date = data.get("date")
        return RunBlockInfo(
            signal=signal if isinstance(signal, str) else None,
            date=date if isinstance(date, str) else None,
        )


class JsonlRunLog:
    """Implementa `RunLog` añadiendo una línea JSON por ejecución."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def append(self, record: RunRecord) -> None:
        """Añade la ejecución como una línea; crea la carpeta si no existe."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "started_at": record.started_at.isoformat(),
            "finished_at": record.finished_at.isoformat(),
            "pages": list(record.pages),
            "limits": dict(record.limits),
            "limits_reached": list(record.limits_reached),
            "signal": record.signal,
            "outcome": record.outcome,
            "error_code": record.error_code,
            "unopened_by_limit": record.unopened_by_limit,
            "top": [
                {"job_id": item.job_id, "position": item.position, "search": item.search}
                for item in record.top
            ],
        }
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(payload, ensure_ascii=False) + "\n")

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta las líneas con `started_at` anterior a `cutoff` y, si `dry_run` es `False`,
        reescribe el fichero sin ellas (temporal y reemplazo). Las ilegibles se conservan.
        """
        if not self._path.exists():
            return ForgetCount(affected=0)
        tmp = self._path.with_name(self._path.name + ".tmp")
        try:
            kept: list[bytes] = []
            old = 0
            unreadable = 0
            for line in self._path.read_bytes().splitlines(keepends=True):
                if not line.strip():
                    kept.append(line)
                    continue
                moment = _line_started_at(line)
                if moment is None:
                    unreadable += 1
                    kept.append(line)
                elif is_before(moment, cutoff):
                    old += 1
                else:
                    kept.append(line)
            if old and not dry_run:
                try:
                    tmp.write_bytes(b"".join(kept))
                    os.replace(tmp, self._path)
                finally:
                    tmp.unlink(missing_ok=True)
        except OSError as exc:
            raise DataStoreError("runs", f"{type(exc).__name__}: {exc}") from exc
        return ForgetCount(affected=old, unreadable=unreadable)


def _line_started_at(line: bytes) -> datetime | None:
    try:
        data = json.loads(line)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    return parse_moment(data.get("started_at"))
