"""Vocabulario de modalidades de trabajo y su traducción al valor canónico."""

from collections.abc import Mapping
from types import MappingProxyType

from job_helper.shared.text import normalize

WORKPLACES: tuple[str, ...] = ("remote", "hybrid", "on_site")

# Sinónimo normalizado (sin mayúsculas ni tildes, espacios reducidos) -> valor canónico.
WORKPLACE_SYNONYMS: Mapping[str, str] = MappingProxyType(
    {
        "remote": "remote",
        "remoto": "remote",
        "en remoto": "remote",
        "teletrabajo": "remote",
        "hybrid": "hybrid",
        "hibrido": "hybrid",
        "on_site": "on_site",
        "on-site": "on_site",
        "on site": "on_site",
        "onsite": "on_site",
        "presencial": "on_site",
    }
)


def to_workplace(value: str) -> str | None:
    """Traduce un texto a su modalidad canónica, o `None` si no la conoce."""
    return WORKPLACE_SYNONYMS.get(" ".join(normalize(value).split()))
