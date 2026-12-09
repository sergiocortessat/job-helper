from pathlib import Path

import pytest

from job_helper.domain.documents.drafts import LetterDraft
from job_helper.domain.documents.letter import render_letter
from job_helper.domain.documents.templates import LETTER_DATA_MARKERS

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
LETTER_TEMPLATE = (FIXTURES / "cover_letter_template.md").read_text(encoding="utf-8")


def _letter_draft(*, paragraphs=("Apertura", "Relevancia", "Motivación")):
    return LetterDraft(paragraphs, ("proj-alpha", "role-beta"))


def test_render_letter_keeps_fixed_lines():
    data = dict.fromkeys(LETTER_DATA_MARKERS, "dato")
    data["COMPANY_NAME"] = "Empresa #1"

    result = render_letter(LETTER_TEMPLATE, _letter_draft(), data)

    assert "%%" not in result
    assert "# Carta de presentación" in result
    assert "A la atención de Empresa \\#1" in result
    assert "Estimado equipo de selección:" in result
    assert "Puesto: dato" in result
    assert "Atentamente," in result
    assert "Apertura" in result
    assert "Relevancia" in result
    assert "Motivación" in result


def test_render_letter_rejects_a_wrong_number_of_paragraphs():
    data = dict.fromkeys(LETTER_DATA_MARKERS, "dato")

    for paragraphs in (("Uno", "Dos"), ("Uno", "Dos", "Tres", "Cuatro")):
        with pytest.raises(ValueError, match="párrafos"):
            render_letter(LETTER_TEMPLATE, _letter_draft(paragraphs=paragraphs), data)


def test_render_letter_collapses_blank_lines_left_by_empty_data():
    data = dict.fromkeys(LETTER_DATA_MARKERS, "dato")
    data["COMPANY_LOCATION"] = ""

    result = render_letter(LETTER_TEMPLATE, _letter_draft(), data)

    assert "\n\n\n" not in result
