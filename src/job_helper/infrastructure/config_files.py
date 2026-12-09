"""Lectura de los ficheros de `config/`."""

import os
from pathlib import Path

import yaml
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria
from job_helper.shared.errors import ConfigNotFoundError, ErrorDetail, InvalidCriteriaError


def load_criteria(path: str | os.PathLike[str]) -> Criteria:
    """Lee y valida el YAML de criterios. Un fichero ausente propaga `FileNotFoundError`."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise InvalidCriteriaError(path, [ErrorDetail(field=None, message=str(error))]) from error
    try:
        return Criteria.model_validate(data)
    except ValidationError as error:
        raise InvalidCriteriaError.from_validation_error(error, path) from error


def load_profile(path: str | os.PathLike[str]) -> str:
    """Devuelve el texto del perfil, leído en UTF-8."""
    return Path(path).read_text(encoding="utf-8")


def load_master_cv(path: str | os.PathLike[str]) -> str:
    """Devuelve el texto del CV maestro; un fichero ausente es `ConfigNotFoundError`."""
    return _read_text(path)


def load_cv_template(path: str | os.PathLike[str]) -> str:
    """Devuelve la plantilla TeX del CV; un fichero ausente es `ConfigNotFoundError`."""
    return _read_text(path)


def load_cover_letter_template(path: str | os.PathLike[str]) -> str:
    """Devuelve la plantilla markdown de la carta; un fichero ausente es
    `ConfigNotFoundError`."""
    return _read_text(path)


def _read_text(path: str | os.PathLike[str]) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise ConfigNotFoundError(path) from error
