from job_helper.shared.escaping import escape_latex, escape_markdown


def test_escape_latex_escapes_special_characters():
    expected = {
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "\\": r"\textbackslash{}",
        "·": r"\textperiodcentered{}",
    }

    for character, escaped in expected.items():
        assert escape_latex("a" + character + "b") == "a" + escaped + "b"

    assert escape_latex("Texto sin especiales") == "Texto sin especiales"


def test_escape_markdown_escapes_only_what_changes_the_format():
    expected = {
        "\\": "\\\\",
        "`": "\\`",
        "*": "\\*",
        "_": "\\_",
        "[": "\\[",
        "]": "\\]",
        "<": "\\<",
        ">": "\\>",
        "|": "\\|",
        "#": "\\#",
    }

    for character, escaped in expected.items():
        assert escape_markdown("a" + character + "b") == "a" + escaped + "b"

    assert escape_markdown("Texto normal") == "Texto normal"


def test_escape_markdown_keeps_phones_percentages_and_parentheses_readable():
    text = "Tel +34 000 000 000 · 100% (Python 3.12)!"

    assert escape_markdown(text) == text


def test_escape_markdown_escapes_list_markers_only_at_line_start():
    assert escape_markdown("+34 y a-b") == "\\+34 y a-b"
    assert escape_markdown("uno\n- dos\n+ tres") == "uno\n\\- dos\n\\+ tres"
