"""Relleno de la plantilla de la carta de presentación."""

import re
from collections.abc import Mapping

from job_helper.domain.documents.drafts import LetterDraft
from job_helper.domain.documents.templates import LETTER_BODY_MARKERS, fill_markers
from job_helper.shared.escaping import escape_markdown


def render_letter(template: str, draft: LetterDraft, data: Mapping[str, str]) -> str:
    """Rellena los marcadores de datos y los párrafos del cuerpo; conserva las líneas fijas.

    Los párrafos del modelo van, en orden, a `LETTER_BODY_MARKERS`. Lanza `ValueError`
    si no son exactamente tantos como marcadores. Todos los valores se escapan para
    Markdown antes de sustituirlos.
    """
    if len(draft.paragraphs) != len(LETTER_BODY_MARKERS):
        raise ValueError(
            f"la carta necesita {len(LETTER_BODY_MARKERS)} párrafos y llegaron "
            f"{len(draft.paragraphs)}"
        )
    values = {name: escape_markdown(value) for name, value in data.items()}
    for name, paragraph in zip(LETTER_BODY_MARKERS, draft.paragraphs, strict=True):
        values[name] = escape_markdown(paragraph)
    # Un dato vacío (p. ej. la ubicación de la empresa) no deja más de una línea en blanco.
    return re.sub(r"\n{3,}", "\n\n", fill_markers(template, values))
