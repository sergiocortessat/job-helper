"""Vocabulario de idiomas y marcas de requisito y de extra de las descripciones."""

from collections.abc import Iterable
from typing import NamedTuple

from job_helper.shared.text import normalize


class Language(NamedTuple):
    """A language with its Spanish and English names and its ISO 639-1 code."""

    spanish: str
    english: str
    code: str

    @property
    def names(self) -> tuple[str, str]:
        return (self.spanish, self.english)


LANGUAGES: tuple[Language, ...] = (
    Language("alemán", "german", "de"),
    Language("francés", "french", "fr"),
    Language("italiano", "italian", "it"),
    Language("portugués", "portuguese", "pt"),
    Language("neerlandés", "dutch", "nl"),
    Language("polaco", "polish", "pl"),
    Language("sueco", "swedish", "sv"),
    Language("chino", "chinese", "zh"),
    Language("japonés", "japanese", "ja"),
    Language("árabe", "arabic", "ar"),
    Language("ruso", "russian", "ru"),
    Language("catalán", "catalan", "ca"),
    Language("euskera", "basque", "eu"),
    Language("gallego", "galician", "gl"),
    Language("español", "spanish", "es"),
    Language("inglés", "english", "en"),
)

LANGUAGE_CODES: frozenset[str] = frozenset(language.code for language in LANGUAGES)

# Marcas que convierten un idioma en requisito.
REQUIREMENT_MARKS: tuple[str, ...] = (
    "imprescindible",
    "obligatorio",
    "nativo",
    "fluido",
    "fluent",
    "required",
    "must",
    "C1",
    "C2",
    "professional",
    "business",
    "working proficiency",
    "speaking",
    "B1",
    "B2",
    "profesional",
    "nivel alto",
)

# Marcas que convierten un idioma en un extra: la frase no descarta.
EXTRA_MARKS: tuple[str, ...] = (
    "valorable",
    "se valorará",
    "plus",
    "deseable",
    "nice to have",
)


def find_language(name: str) -> Language | None:
    """Devuelve el idioma del vocabulario con ese nombre, sin mayúsculas ni tildes."""
    key = normalize(name).strip()
    for language in LANGUAGES:
        if key in (normalize(language.spanish), normalize(language.english)):
            return language
    return None


def is_known_language(name: str) -> bool:
    """Dice si el nombre, en español o en inglés, está en el vocabulario."""
    return find_language(name) is not None


def accepted_languages(accepted: Iterable[str]) -> frozenset[Language]:
    """Devuelve los idiomas aceptados: aceptar uno de sus nombres acepta los dos.

    Los nombres que no están en el vocabulario se ignoran.
    """
    found = (find_language(name) for name in accepted)
    return frozenset(language for language in found if language is not None)


def accepted_names(accepted: Iterable[str]) -> frozenset[str]:
    """Devuelve los dos nombres de cada idioma aceptado."""
    return frozenset(name for language in accepted_languages(accepted) for name in language.names)
