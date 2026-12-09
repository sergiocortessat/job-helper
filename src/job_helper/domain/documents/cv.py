"""Relleno de la plantilla LaTeX del CV con contenido del maestro."""

from collections.abc import Sequence

from job_helper.domain.documents.drafts import CvDraft
from job_helper.domain.documents.master import MasterCv, MasterProject, MasterRole
from job_helper.domain.documents.templates import (
    CV_MARKERS,
    fill_markers,
    omit_empty_sections,
    require_markers,
)
from job_helper.shared.escaping import escape_latex


def render_cv(template: str, draft: CvDraft, master: MasterCv) -> str:
    """Rellena los cuatro bloques del CV con contenido del maestro y texto escapado.

    `draft.skills` son ids de secciones de habilidades y `draft.ids` la selección de
    proyectos, puestos y viñetas. Emite `\\role` e `itemize` y escapa para LaTeX.
    Una sección sin contenido (sin proyectos, por ejemplo) se omite con su título.
    """
    require_markers(template, CV_MARKERS)
    selected = frozenset(draft.ids)
    values = {
        "SUMMARY": escape_latex(draft.summary),
        "TECHNICAL_SKILLS": _skills_block(draft.skills, master),
        "PROJECTS": _projects_block(selected, master),
        "EXPERIENCE": _experience_block(selected, master),
    }
    return fill_markers(omit_empty_sections(template, values), values)


def _skills_block(skills: Sequence[str], master: MasterCv) -> str:
    chosen = frozenset(skills)
    return "\n\n".join(
        r"\textbf{" + escape_latex(section.title) + ":}\n" + escape_latex(section.text)
        for section in master.sections
        if section.is_skill and section.id in chosen
    )


def _projects_block(selected: frozenset[str], master: MasterCv) -> str:
    return "\n\n\\vspace{3pt}\n\n".join(
        _project_block(project, selected)
        for project in master.projects
        if _is_picked(project, selected)
    )


def _experience_block(selected: frozenset[str], master: MasterCv) -> str:
    return "\n\n\\vspace{4pt}\n\n".join(
        _role_block(role, selected) for role in master.roles if _is_picked(role, selected)
    )


def _is_picked(item: MasterProject | MasterRole, selected: frozenset[str]) -> bool:
    """El elemento está elegido, o lo está alguna de sus viñetas."""
    return item.id in selected or any(bullet.id in selected for bullet in item.bullets)


def _project_block(project: MasterProject, selected: frozenset[str]) -> str:
    head = r"\textbf{" + escape_latex(project.title) + "}"
    if project.note:
        head += r" \hfill \textit{" + escape_latex(project.note) + "}"
    bullets = _picked_bullets(project, selected)
    return head + "\n\n" + _itemize(bullets) if bullets else head


def _role_block(role: MasterRole, selected: frozenset[str]) -> str:
    head = "\n".join(
        [
            r"\role",
            "{" + escape_latex(role.title) + "}",
            "{" + escape_latex(role.period) + "}",
            "{" + escape_latex(role.company) + "}",
            "{" + escape_latex(role.location) + "}",
        ]
    )
    bullets = _picked_bullets(role, selected)
    return head + "\n\n" + _itemize(bullets) if bullets else head


def _picked_bullets(item: MasterProject | MasterRole, selected: frozenset[str]) -> tuple[str, ...]:
    """Viñetas seleccionadas; si el elemento entero está elegido, todas las suyas."""
    chosen = [bullet for bullet in item.bullets if bullet.id in selected]
    if not chosen and item.id in selected:
        chosen = list(item.bullets)
    return tuple(escape_latex(bullet.text) for bullet in chosen)


def _itemize(texts: Sequence[str]) -> str:
    items = "\n\n".join(r"    \item " + text for text in texts)
    return "\\begin{itemize}\n" + items + "\n\\end{itemize}"
