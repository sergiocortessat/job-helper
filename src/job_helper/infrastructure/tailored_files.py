"""Ficheros de `data/tailored/` con los documentos adaptados (`TailoredDocuments`)."""

import os
import re
from datetime import date, datetime
from pathlib import Path

from job_helper.application.forget_result import ForgetCount
from job_helper.shared.errors import DataStoreError
from job_helper.shared.text import slugify

_STORE = "tailored"
_RELATIVE_DIR = f"data/{_STORE}"
_DATED_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})-.+\.(tex|md)$")


class FileTailoredDocuments:
    """Escribe el CV y la carta pedidos con la fecha de generación en el nombre."""

    def __init__(self, directory: str | os.PathLike[str]) -> None:
        self._directory = Path(directory)

    def write(
        self,
        *,
        job_id: str,
        generated_on: date,
        company: str,
        person: str,
        cv: str | None,
        letter: str | None,
        force: bool,
    ) -> tuple[str, ...]:
        """Escribe los documentos pedidos; sin `force` conserva lo existente.

        El CV solo se escribe si `cv` no es `None` y la carta si `letter` no es `None`.
        Devuelve las rutas relativas escritas o conservadas. Un fallo de escritura es
        `DataStoreError` con `store="tailored"`.
        """
        names = _names(
            job_id, generated_on, company, person, cv=cv is not None, letter=letter is not None
        )
        targets: list[tuple[str, str]] = []
        if cv is not None:
            targets.append((names[0], cv))
        if letter is not None:
            targets.append((names[-1], letter))
        paths: list[str] = []
        try:
            self._directory.mkdir(parents=True, exist_ok=True)
            for name, text in targets:
                relative = f"{_RELATIVE_DIR}/{name}"
                path = self._directory / name
                if path.exists() and not force:
                    paths.append(f"{relative} (conservado)")
                    continue
                _atomic_write(path, text)
                paths.append(relative)
        except OSError as error:
            raise DataStoreError(_STORE, f"{type(error).__name__}: {error}") from error
        return tuple(paths)

    def existing(
        self, *, job_id: str, generated_on: date, company: str, person: str, cv: bool, letter: bool
    ) -> tuple[str, ...]:
        """Rutas de los ficheros pedidos que ya existen, marcadas como conservadas."""
        return tuple(
            f"{_RELATIVE_DIR}/{name} (conservado)"
            for name in _names(job_id, generated_on, company, person, cv=cv, letter=letter)
            if (self._directory / name).exists()
        )

    def forget_before(self, cutoff: datetime, *, dry_run: bool) -> ForgetCount:
        """Cuenta los documentos con fecha de nombre anterior al día de `cutoff` y, si
        `dry_run` es `False`, los borra. Los nombres sin fecha legible se conservan y cuentan
        aparte.
        """
        old: list[Path] = []
        unreadable = 0
        try:
            if self._directory.is_dir():
                for path in self._directory.iterdir():
                    day = _file_day(path)
                    if day is None:
                        if path.is_file():
                            unreadable += 1
                    elif day < cutoff.date():
                        old.append(path)
            if not dry_run:
                for path in old:
                    path.unlink()
        except OSError as error:
            raise DataStoreError(_STORE, f"{type(error).__name__}: {error}") from error
        return ForgetCount(affected=len(old), unreadable=unreadable)


def _names(
    job_id: str, generated_on: date, company: str, person: str, *, cv: bool, letter: bool
) -> tuple[str, ...]:
    """Nombres de los documentos pedidos: el CV y la carta, solo los que se piden.

    `AAAA-MM-DD-<id>-CV-<persona>-<empresa>.tex` y
    `AAAA-MM-DD-<id>-cover-letter-<persona>-<empresa>.md`.
    La persona y la empresa pasan por `slugify`; sin empresa queda `sin-empresa`.
    """
    stem = f"{generated_on.isoformat()}-{job_id}"
    company_part = slugify(company) or "sin-empresa"
    person_part = slugify(person)
    names: list[str] = []
    if cv:
        names.append("-".join([stem, *_kind_parts("CV", person_part, company_part)]) + ".tex")
    if letter:
        names.append(
            "-".join([stem, *_kind_parts("cover-letter", person_part, company_part)]) + ".md"
        )
    return tuple(names)


def _kind_parts(kind: str, person_part: str, company_part: str) -> list[str]:
    """El tipo de documento, la persona (si hay) y la empresa."""
    return [part for part in (kind, person_part, company_part) if part]


def _atomic_write(path: Path, text: str) -> None:
    """Escribe en un temporal y lo mueve: el destino nunca queda a medias."""
    temporary = path.with_name(f".{path.name}.tmp")
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _file_day(path: Path) -> date | None:
    match = _DATED_NAME.match(path.name)
    if match is None or not path.is_file():
        return None
    try:
        return date.fromisoformat(match.group(1))
    except ValueError:
        return None
