"""Marcadores `%%NOMBRE%%` de las plantillas: relleno y comprobación del resultado."""

import re
from collections.abc import Mapping, Sequence

CV_MARKERS: tuple[str, ...] = ("SUMMARY", "TECHNICAL_SKILLS", "PROJECTS", "EXPERIENCE")
LETTER_DATA_MARKERS: tuple[str, ...] = (
    "FULL_NAME",
    "CONTACT",
    "LINKS",
    "LOCATION",
    "DATE",
    "COMPANY_NAME",
    "COMPANY_LOCATION",
    "JOB_TITLE",
)
LETTER_BODY_MARKERS: tuple[str, ...] = ("OPENING", "RELEVANCE", "MOTIVATION")

# Solo mayúsculas y `_`: un comentario como `%% Skills %%` no es un marcador.
_MARKER = re.compile(r"%%([A-Z_]+)%%")


def require_markers(template: str, names: Sequence[str]) -> None:
    """Lanza `ValueError` si a la plantilla le falta alguno de los marcadores."""
    missing = tuple(name for name in names if f"%%{name}%%" not in template)
    if missing:
        raise ValueError(f"bloques ausentes en la plantilla: {', '.join(missing)}")


def omit_empty_sections(template: str, values: Mapping[str, str]) -> str:
    """Quita de la plantilla los marcadores sin contenido y el `\\section` que los encabeza.

    Un marcador cuyo valor está vacío se borra junto con la línea `\\section*{...}` que
    tiene justo encima (solo líneas en blanco entre medias). Así una sección sin nada
    no deja un título huérfano. Un marcador que no va solo en su línea se rellena con
    texto vacío, como siempre.
    """
    for name, value in values.items():
        if value.strip():
            continue
        pattern = re.compile(
            r"(?:^[ \t]*\\section\*?\{[^\n]*\}[ \t]*\n(?:[ \t]*\n)*)?"
            rf"^[ \t]*%%{re.escape(name)}%%[ \t]*(?:\n|$)(?:[ \t]*\n)*",
            re.MULTILINE,
        )
        template = pattern.sub("", template)
    return template


def fill_markers(template: str, values: Mapping[str, str]) -> str:
    """Sustituye cada marcador por su valor y comprueba el resultado.

    Lanza `ValueError` si queda un marcador sin valor o si las llaves del TeX quedan
    desequilibradas. El caso de uso traduce ese fallo a `InvalidTailorResponseError`.
    """

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise ValueError(f"marcador sin valor: {name}")
        return values[name]

    result = _MARKER.sub(replace, template)
    leftover = _MARKER.search(result)
    if leftover is not None:
        raise ValueError(f"marcador sin rellenar: {leftover.group(1)}")
    if not _balanced_braces(result):
        raise ValueError("llaves desequilibradas en el documento")
    return result


def _balanced_braces(text: str) -> bool:
    """Cuenta `{` y `}` ignorando los escapados con `\\`."""
    depth = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth < 0:
                return False
        index += 1
    return depth == 0
