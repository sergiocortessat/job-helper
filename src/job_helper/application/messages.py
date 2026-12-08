"""Textos de las líneas de aviso y de «Parecida a» que comparten la vista y la shortlist."""

from collections.abc import Sequence

from job_helper.application.daily_result import RunWarning
from job_helper.application.offer_results import RelatedOffer
from job_helper.shared.text import truncated_similarity

UNCITED_MARK = "sin cita de la oferta"


_WARNING_TEXT: dict[str, str] = {
    "empty_search": "Búsqueda sin tarjetas",
    "skipped_card": "Tarjeta saltada",
    "skipped_job": "Oferta saltada",
    "memory_unavailable": "Memoria semántica no disponible",
}


def warning_lines(warnings: Sequence[RunWarning]) -> list[str]:
    """Líneas del bloque «Avisos»: los recuentos y una línea por aviso."""
    cards = sum(1 for warning in warnings if warning.kind == "skipped_card")
    jobs = sum(1 for warning in warnings if warning.kind == "skipped_job")
    lines = [f"Tarjetas saltadas: {cards}. Ofertas saltadas: {jobs}."]
    for warning in warnings:
        line = f"{_WARNING_TEXT[warning.kind]}: {warning.subject}"
        if warning.missing:
            line += f" (falta: {', '.join(warning.missing)})"
        elif warning.kind == "empty_search":
            line += " (puede que no haya ofertas o que LinkedIn haya cambiado la página)"
        lines.append(line)
    return lines


_STATE_LABELS = {"applied": "aplicada", "rejected": "rechazada"}


def similar_line(similar: RelatedOffer) -> str:
    """Línea «Parecida a» de una oferta parecida, sin el guion de lista ni escapes."""
    state = _STATE_LABELS[similar.state]
    return f"Parecida a: {similar.title} ({state}, {truncated_similarity(similar.score)})"
