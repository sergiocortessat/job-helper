"""Escapado de texto libre para LaTeX y para Markdown."""

import re

_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "·": r"\textperiodcentered{}",
}
_LATEX_SPECIAL = re.compile(r"[\\&%$#_{}~^·]")

# Solo lo que cambia el formato dentro de una línea, más `+`, `-` y `>` al empezarla.
_MARKDOWN_SPECIAL = re.compile(r"[\\`*_\[\]<>|#]|^[+\-]", re.MULTILINE)


def escape_latex(text: str) -> str:
    """Escapa `& % $ # _ { } ~ ^ \\` para LaTeX y cambia `·` por su comando, que `T1` no trae."""
    return _LATEX_SPECIAL.sub(lambda match: _LATEX_ESCAPES[match.group()], text)


def escape_markdown(text: str) -> str:
    """Antepone `\\` a los caracteres que cambiarían el formato en Markdown."""
    return _MARKDOWN_SPECIAL.sub(lambda match: "\\" + match.group(), text)
