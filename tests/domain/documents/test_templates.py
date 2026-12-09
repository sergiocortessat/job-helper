from pathlib import Path

import pytest

from job_helper.domain.documents.templates import CV_MARKERS, fill_markers, omit_empty_sections

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
CV_TEMPLATE = (FIXTURES / "cv_template.tex").read_text(encoding="utf-8")


def test_fill_markers_leaves_no_markers():
    values = {name: f"bloque {name}" for name in CV_MARKERS}

    result = fill_markers(CV_TEMPLATE, values)

    assert "%%" not in result
    assert all(f"bloque {name}" in result for name in CV_MARKERS)
    assert r"\documentclass{article}" in result
    assert r"\begin{document}" in result
    assert "Education" in result
    assert r"\end{document}" in result


def test_fill_markers_rejects_balanced_braces_failure():
    with pytest.raises(ValueError, match="llaves"):
        fill_markers("%%SUMMARY%%", {"SUMMARY": "{sin cierre"})

    assert fill_markers("%%SUMMARY%%", {"SUMMARY": r"\textbackslash{}"}) == r"\textbackslash{}"


def test_fill_markers_rejects_unknown_marker():
    with pytest.raises(ValueError, match="marcador"):
        fill_markers("%%SUMMARY%% %%DESCONOCIDO%%", {"SUMMARY": "texto"})

    with pytest.raises(ValueError, match="marcador"):
        fill_markers("%%SUMMARY%%", {"SUMMARY": "%%OTRO%%"})


def test_fill_markers_ignores_comments_that_are_not_markers():
    template = "%% Skills %%\n%%SUMMARY%%"

    assert fill_markers(template, {"SUMMARY": "texto"}) == "%% Skills %%\ntexto"


def test_omit_empty_sections_drops_marker_and_its_title():
    template = "\\section*{Uno}\n\n%%SUMMARY%%\n\n\\section*{Dos}\n\n%%PROJECTS%%\n\nfin\n"

    result = omit_empty_sections(template, {"SUMMARY": "texto", "PROJECTS": ""})

    assert result == "\\section*{Uno}\n\n%%SUMMARY%%\n\nfin\n"


def test_omit_empty_sections_keeps_sections_with_content():
    template = "\\section*{Uno}\n\n%%SUMMARY%%\n"

    assert omit_empty_sections(template, {"SUMMARY": "texto"}) == template


def test_omit_empty_sections_ignores_a_title_that_is_not_right_above():
    template = "\\section*{Uno}\n\nIntro\n\n%%SUMMARY%%\nfin\n"

    result = omit_empty_sections(template, {"SUMMARY": " "})

    assert result == "\\section*{Uno}\n\nIntro\n\nfin\n"
