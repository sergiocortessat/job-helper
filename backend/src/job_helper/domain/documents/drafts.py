"""Borradores que propone el modelo: texto libre e ids del maestro."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CvDraft:
    """Lo que propone el modelo para el CV: resumen, habilidades e ids del maestro.

    `skills` son ids de secciones de habilidades; `ids` es la selección de proyectos,
    puestos y viñetas. `analysis` se comparte con la carta y no se recalcula.
    """

    summary: str
    skills: tuple[str, ...]
    ids: tuple[str, ...]
    analysis: str = ""


@dataclass(frozen=True)
class LetterDraft:
    """Lo que propone el modelo para la carta: párrafos y los ids en los que se apoya."""

    paragraphs: tuple[str, ...]
    ids: tuple[str, ...] = ()
