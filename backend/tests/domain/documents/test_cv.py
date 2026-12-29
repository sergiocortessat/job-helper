from pathlib import Path

import pytest

from job_helper.domain.documents.cv import render_cv
from job_helper.domain.documents.drafts import CvDraft
from job_helper.domain.documents.master import parse_master

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
MASTER = (FIXTURES / "master_cv.md").read_text(encoding="utf-8")
CV_TEMPLATE = (FIXTURES / "cv_template.tex").read_text(encoding="utf-8")

SKILLS = ("skill-backend",)
IDS = ("proj-alpha", "role-beta")


def _cv_draft(*, summary="Resumen con un 100% de encaje", skills=SKILLS, ids=IDS):
    return CvDraft(summary, skills, ids)


def test_render_cv_emits_role_and_itemize():
    master = parse_master(MASTER)

    result = render_cv(CV_TEMPLATE, _cv_draft(), master)

    assert "%%" not in result
    assert r"\role" in result
    assert r"\begin{itemize}" in result
    assert r"\item" in result
    assert r"\textbf{Backend:}" in result
    assert r"100\%" in result
    assert "Proyecto Alfa" in result
    assert "Puesto Beta" in result
    assert r"\documentclass{article}" in result
    assert "Education" in result


def test_render_cv_rejects_missing_blocks():
    with pytest.raises(ValueError, match="bloques"):
        render_cv("%%SUMMARY%%", _cv_draft(), parse_master(MASTER))


def test_render_cv_omits_the_projects_section_when_nothing_is_selected():
    template = (
        "\\section*{Resumen}\n\n%%SUMMARY%%\n\n\\section*{Habilidades}\n\n%%TECHNICAL_SKILLS%%\n\n"
        "\\section*{Proyectos}\n\n%%PROJECTS%%\n\n\\section*{Experiencia}\n\n%%EXPERIENCE%%\n"
    )

    result = render_cv(template, _cv_draft(ids=("role-beta",)), parse_master(MASTER))

    assert "Proyectos" not in result
    assert "Proyecto Alfa" not in result
    assert "\\section*{Experiencia}" in result
    assert "Puesto Beta" in result
    assert "%%" not in result
