"""Vista en markdown del resultado de adaptar los documentos."""

from job_helper.application.tailor_result import TailorResult

_TRACING_NOTICE = (
    "Trazas desactivadas durante la generación (LANGSMITH_TRACING=false): "
    "no se envían trazas a LangSmith."
)


def _cell(text: object) -> str:
    """Escapa lo que rompe una fila de tabla: `|` y los saltos de línea."""
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def tailor_markdown(result: TailorResult) -> str:
    """Ficheros escritos o conservados, día de generación y aviso de trazas apagadas.

    Solo lleva rutas, la fecha y el aviso: nunca contenido del maestro, de la oferta
    ni de los documentos.
    """
    lines = [f"## Documentos adaptados del {result.generated_on:%Y-%m-%d}", ""]
    if result.files:
        lines.extend(f"- {_cell(path)}" for path in result.files)
    else:
        lines.append("No se escribió ningún fichero.")
    if result.tracing_disabled:
        lines.extend(["", f"**Aviso:** {_TRACING_NOTICE}"])
    return "\n".join(lines)
