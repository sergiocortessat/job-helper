import pytest

from job_helper.shared.text import (
    contains_term,
    normalize,
    slugify,
    split_sentences,
    truncated_similarity,
)


def test_normalize_lowercases_and_strips_accents():
    assert normalize("Prácticas") == normalize("PRACTICAS")
    assert normalize("Prácticas") == "practicas"


def test_contains_term_whole_word():
    assert contains_term("Backend PHP Senior", "PHP")
    assert not contains_term("Experiencia con PHPUnit", "PHP")


@pytest.mark.parametrize(
    "text",
    ["Pythonista", "MyPython", "Python3", "python_dev"],
)
def test_contains_term_rejects_letter_digit_or_underscore_around(text):
    assert not contains_term(text, "Python")


def test_contains_term_ignores_case_and_accents():
    assert contains_term("Contrato de PRÁCTICAS remuneradas", "practicas")


def test_contains_term_phrase_with_symbols():
    description = "Puesto con Guardias 24/7 y 100% presencial en Valencia."
    assert contains_term(description, "guardias 24/7")
    assert contains_term(description, "100% presencial")
    assert contains_term(
        "Oferta de Apuestas Ficticias del Turia S.L.", "Apuestas Ficticias del Turia S.L."
    )


@pytest.mark.parametrize("term", ["", "   ", "\t\n"])
def test_contains_term_empty_term_never_matches(term):
    assert not contains_term("Backend PHP Senior", term)
    assert not contains_term("", term)


def test_split_sentences():
    text = "Buscamos backend. Trabajarás con Python 3.12\nEquipo remoto!  "
    assert split_sentences(text) == [
        "Buscamos backend.",
        "Trabajarás con Python 3.12",
        "Equipo remoto!",
    ]


def test_split_sentences_question_semicolon_and_end_of_text():
    text = "¿Te interesa? Escríbenos; respondemos pronto."
    assert split_sentences(text) == ["¿Te interesa?", "Escríbenos;", "respondemos pronto."]


def test_split_sentences_drops_empty():
    assert split_sentences("Uno.\n\n   \nDos.") == ["Uno.", "Dos."]
    assert split_sentences("") == []


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (0.798, "0,79"),
        (0.999, "0,99"),
        (0.8, "0,80"),
        (0.81, "0,81"),
        (0.80999999, "0,80"),
        (0.0, "0,00"),
        (1.0, "1,00"),
    ],
)
def test_truncated_similarity_truncates_with_decimal_comma(score, expected):
    assert truncated_similarity(score) == expected


def test_slugify_gives_a_safe_file_name_part():
    assert slugify("Ñandú & Hijos, S.L.") == "nandu-hijos-s-l"
    assert slugify("../../etc/passwd") == "etc-passwd"
    assert slugify("  ---  ") == ""
    assert slugify("") == ""


def test_slugify_cuts_without_leaving_a_trailing_dash():
    assert slugify("aaaa bbbb", max_length=5) == "aaaa"
    assert len(slugify("x" * 100)) == 40
