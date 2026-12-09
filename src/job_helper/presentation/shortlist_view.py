"""Vistas en markdown del resultado del día para el notebook."""

from collections.abc import Sequence

from job_helper.application.daily_result import SCORE_NAMES, DailyResult
from job_helper.application.forget_result import ForgetResult
from job_helper.application.messages import UNCITED_MARK, similar_line, warning_lines
from job_helper.application.offer_results import (
    MarkResult,
    OfferSummary,
    ReopenResult,
    SimilarOffersResult,
)
from job_helper.shared.errors import JobHelperError
from job_helper.shared.linkedin_urls import linkedin_job_url
from job_helper.shared.text import truncated_similarity

_SCORE_LABELS: dict[str, str] = {
    "stack": "Stack",
    "seniority": "Seniority",
    "workplace_location": "Modalidad y lugar",
    "salary": "Salario",
    "company_size": "Tamaño",
}


def _cell(text: object) -> str:
    """Escapa lo que rompe una fila de tabla: `|` y los saltos de línea."""
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def _score(value: float | None) -> str:
    return "—" if value is None else f"{value:.1f}"


def _table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return lines


def checks_markdown(problems: Sequence[str]) -> str:
    """Lista los problemas de arranque o dice que todo está listo."""
    if not problems:
        return "Todo está listo."
    return "\n".join(["**Antes de ejecutar:**", "", *(f"- {_cell(item)}" for item in problems)])


def shortlist_markdown(result: DailyResult) -> str:
    """Muestra el top del día, los motivos de cada oferta y el resumen."""
    lines = [f"## Top del {result.run_at:%Y-%m-%d %H:%M}", ""]
    if not result.top:
        lines.append("No hay ofertas en el top.")
    else:
        header = [
            "ID",
            "Puesto",
            "Empresa",
            "Total",
            *(_SCORE_LABELS[name] for name in SCORE_NAMES),
            "Enlace",
        ]
        rows = [
            [
                _cell(entry.job_id),
                f"{position}. {_cell(entry.title)}",
                _cell(entry.company),
                f"{entry.total:.2f}",
                *(_score(entry.scores.get(name)) for name in SCORE_NAMES),
                f"[abrir]({entry.url})",
            ]
            for position, entry in enumerate(result.top, start=1)
        ]
        lines.extend(_table(header, rows))
        lines.extend(["", "### Motivos"])
        for position, entry in enumerate(result.top, start=1):
            lines.extend(["", f"**{position}. {_cell(entry.title)} ({_cell(entry.company)})**", ""])
            lines.extend(
                f"- {name}: {_cell(reason)}"
                + (f" ({UNCITED_MARK})" if name in entry.uncited else "")
                for name, reason in entry.reasons.items()
            )
            lines.extend(f"- {_cell(similar_line(similar))}" for similar in entry.similar)
    limits = ", ".join(result.limits_reached) if result.limits_reached else "ninguno"
    lines.extend(
        [
            "",
            "### Resumen",
            "",
            f"- Ofertas abiertas: {result.opened}",
            f"- Ya vistas (saltadas): {result.already_seen}",
            f"- Duplicados: {result.duplicates}",
            f"- Límites alcanzados: {_cell(limits)}",
            f"- Candidatas sin abrir por el límite: {result.unopened_by_limit}",
        ]
    )
    if result.score_errors:
        lines.append(f"- Fallos de puntuación: {len(result.score_errors)}")
        lines.extend(
            f"  - {_cell(failure.title)} ({_cell(failure.job_id)}): {_cell(failure.code)}"
            for failure in result.score_errors
        )
    else:
        lines.append("- Fallos de puntuación: ninguno")
    if result.top:
        lines.extend(["", "### Posición en LinkedIn", ""])
        lines.extend(
            f"- {position}. {_cell(entry.title)}: posición {entry.position} "
            f"en la búsqueda «{_cell(entry.search)}»"
            for position, entry in enumerate(result.top, start=1)
        )
    if result.warnings:
        lines.extend(["", "### Avisos", ""])
        lines.extend(f"- {_cell(line)}" for line in warning_lines(result.warnings))
    return "\n".join(lines)


def discards_markdown(result: DailyResult) -> str:
    """Muestra una tabla con las ofertas descartadas, la fase, la regla y el término."""
    lines = ["## Descartes", ""]
    if not result.discards:
        lines.append("No hay descartes.")
        return "\n".join(lines)
    rows = [
        [
            f"{_cell(item.title)} ({_cell(item.company)})",
            _cell(item.phase),
            _cell(item.rule),
            _cell(item.matched),
        ]
        for item in result.discards
    ]
    lines.extend(_table(["Oferta", "Fase", "Regla", "Término"], rows))
    return "\n".join(lines)


def offers_markdown(records: Sequence[OfferSummary]) -> str:
    """Muestra una tabla con id, título, empresa, estado, nota o regla, fecha y URL de cada oferta.

    La URL es la guardada o, si no la hay, la de LinkedIn construida con el `job_id`.
    """
    lines = ["## Ofertas", ""]
    if not records:
        lines.append("No hay ofertas.")
        return "\n".join(lines)
    rows = []
    for record in records:
        detail = _score(record.score) if record.score is not None else record.excluded_rule
        when = record.marked_at or record.first_seen
        rows.append(
            [
                _cell(record.job_id),
                _cell(record.title or "—"),
                _cell(record.company or "—"),
                _cell(record.state),
                _cell(detail or "—"),
                f"{when:%Y-%m-%d %H:%M}",
                _cell(record.url or linkedin_job_url(record.job_id)),
            ]
        )
    lines.extend(
        _table(["ID", "Título", "Empresa", "Estado", "Nota o regla", "Fecha", "URL"], rows)
    )
    return "\n".join(lines)


def mark_markdown(result: MarkResult) -> str:
    """Resumen de una oferta marcada como aplicada o rechazada, con el aviso de la memoria."""
    record = result.record
    title = record.title or linkedin_job_url(record.job_id)
    when = record.marked_at or record.first_seen
    text = (
        f"Oferta {_cell(record.job_id)} ({_cell(title)}) marcada como {record.state} "
        f"el {when:%Y-%m-%d %H:%M}."
    )
    if result.memory == "missing":
        text += " La oferta no estaba en la memoria: solo se marcó en el almacén de estados."
    elif result.memory == "unavailable":
        text += " Memoria no actualizada: falló la memoria semántica."
    return text


def reopen_markdown(result: ReopenResult) -> str:
    """Resumen de `mark reopen`: la oferta se borró o no estaba, con el aviso de la memoria."""
    job_id = _cell(result.job_id)
    if result.removed:
        text = f"Oferta {job_id} reabierta: se abrirá y puntuará de nuevo si LinkedIn la muestra."
    else:
        text = f"La oferta {job_id} no estaba en el almacén."
    if not result.memory_ok:
        text += " Memoria no actualizada: falló la memoria semántica."
    return text


def similar_markdown(result: SimilarOffersResult) -> str:
    """Tabla de las ofertas guardadas más parecidas a una, con el umbral de «Parecida a» debajo.

    Si la oferta no está en la memoria o no hay otras guardadas, lo dice en una línea.
    """
    job_id = _cell(result.job_id)
    if result.offers is None:
        return f"La oferta {job_id} no está en la memoria."
    if not result.offers:
        return f"No hay otras ofertas guardadas en la memoria parecidas a {job_id}."
    rows = [
        [
            truncated_similarity(offer.score),
            _cell(offer.job_id),
            _cell(offer.title or "—"),
            _cell(offer.company or "—"),
            _cell(offer.state),
            _cell(linkedin_job_url(offer.job_id)),
        ]
        for offer in result.offers
    ]
    lines = [f"## Parecidas a {job_id}", ""]
    lines.extend(_table(["Parecido", "ID", "Título", "Empresa", "Estado", "URL"], rows))
    lines.extend(
        [
            "",
            f"Umbral de «Parecida a»: {truncated_similarity(result.threshold)} "
            "(esta búsqueda no lo aplica).",
        ]
    )
    return "\n".join(lines)


_STORE_LABELS: dict[str, str] = {
    "offers": "Estado de ofertas",
    "memory": "Memoria semántica",
    "shortlists": "Shortlists",
    "runs": "Registro de ejecuciones",
    "tailored": "Documentos adaptados",
}


def forget_markdown(result: ForgetResult) -> str:
    """Recuento por almacén de lo olvidado (o que se olvidaría) y la fecha de corte.

    Solo lleva recuentos, nombres de almacén y códigos de fallo, nunca datos de ofertas.
    """
    cutoff = result.cutoff.strftime("%Y-%m-%d")
    if result.dry_run:
        lines = [f"## Simulación: se olvidaría lo anterior a {cutoff}", ""]
        affected_header = "Se borrarían"
    else:
        lines = [f"## Olvidado lo anterior a {cutoff}", ""]
        affected_header = "Borrados"
    rows = []
    for item in result.stores:
        label = _STORE_LABELS.get(item.store, item.store)
        if item.count is None:
            rows.append([_cell(label), "—", "—", _cell(f"falló: {item.error_code}")])
        else:
            rows.append(
                [_cell(label), str(item.count.affected), str(item.count.unreadable), "correcto"]
            )
    lines.extend(
        _table(["Almacén", affected_header, "Conservados sin fecha legible", "Estado"], rows)
    )
    if result.failed:
        lines.extend(["", "**Almacenes que fallaron:**", ""])
        for item in result.failed:
            label = _STORE_LABELS.get(item.store, item.store)
            lines.append(
                f"- {_cell(label)}: `{_cell(item.error_code)}`: {_cell(item.error_message)}"
            )
    return "\n".join(lines)


def error_markdown(error: JobHelperError) -> str:
    """Muestra el código, el mensaje y los detalles de un error, sin traza."""
    message = str(error.args[0]) if error.args else ""
    lines = [f"**Error `{error.code}`:** {_cell(message)}"]
    if error.details:
        lines.append("")
        for detail in error.details:
            field = detail.field if detail.field is not None else "(raíz)"
            lines.append(f"- {_cell(field)}: {_cell(detail.message)}")
    return "\n".join(lines)
