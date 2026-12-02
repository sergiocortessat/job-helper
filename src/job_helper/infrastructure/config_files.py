"""Lectura de los ficheros de `config/`."""

import os
from pathlib import Path

import yaml
from pydantic import ValidationError

from job_helper.domain.criteria import Criteria
from job_helper.shared.errors import ErrorDetail, InvalidCriteriaError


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
