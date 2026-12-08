"""Escritor del resultado del día en un fichero markdown por fecha."""

from pathlib import Path

from job_helper.application.daily_result import DailyResult, ShortlistEntry
from job_helper.application.messages import UNCITED_MARK, similar_line, warning_lines
from job_helper.domain.models import SCORE_NAMES

_SCORE_LABELS: dict[str, str] = {
    "stack": "Stack",
    "seniority": "Seniority",
    "workplace_location": "Modalidad y ubicación",
    "salary": "Salario",
    "company_size": "Tamaño de la empresa",
}


class MarkdownShortlistWriter:
    """Añade cada ejecución al fichero `AAAA-MM-DD.md` de su día."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def write(self, result: DailyResult) -> None:
        """Añade una sección con la hora de la ejecución; crea el fichero si no existe."""
        self._directory.mkdir(parents=True, exist_ok=True)
        path = self._directory / f"{result.run_at:%Y-%m-%d}.md"
        lines: list[str] = []
        if not path.exists():
            lines += [f"# Shortlist {result.run_at:%Y-%m-%d}", ""]
        lines += [f"## {result.run_at:%H:%M}", ""]
        if result.warnings:
            lines += ["### Avisos", ""]
            lines += [f"- {line}" for line in warning_lines(result.warnings)]
            lines.append("")
        if not result.top:
            lines += [
                f"Ninguna oferta nueva llegó al umbral de {result.min_score:g} puntos.",
                "",
            ]
        for entry in result.top:
            lines += _entry_lines(entry)
        with path.open("a", encoding="utf-8") as file:
            file.write("\n".join(lines))


def _entry_lines(entry: ShortlistEntry) -> list[str]:
    lines = [f"### {entry.title} - {entry.company}", "", f"Total: {entry.total:.1f}", ""]
    for name in SCORE_NAMES:
        label = _SCORE_LABELS[name]
        score = entry.scores.get(name)
        shown = "sin dato" if score is None else f"{score:.1f}"
        lines.append(f"- {label}: {shown}")
    lines.append("")
    for name in SCORE_NAMES:
        label = _SCORE_LABELS[name]
        reason = entry.reasons.get(name)
        if reason:
            mark = f" ({UNCITED_MARK})" if name in entry.uncited else ""
            lines.append(f"- {label}: {reason}{mark}")
    for similar in entry.similar:
        lines.append(f"- {similar_line(similar)}")
    lines += ["", f"Enlace: {entry.url}", ""]
    return lines
