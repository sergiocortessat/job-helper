"""HTML of a description to plain text (RF-12, CB-06)."""

import pytest

from job_helper.infrastructure.sources.html_text import html_to_text


def test_paragraphs_and_list_items_keep_their_lines() -> None:
    html = "<p>One</p><ul><li>Alpha</li><li>Beta</li></ul>"
    assert html_to_text(html) == "One\n\n- Alpha\n- Beta"


def test_script_and_style_contents_are_dropped() -> None:
    html = "<style>p {color: red}</style><p>Hello</p><script>var token = 'x';</script>"
    assert html_to_text(html) == "Hello"


def test_entities_are_decoded_once_and_stay_text() -> None:
    html = "&lt;b&gt;bold&lt;/b&gt; &amp; &quot;x&quot; &amp;lt;"
    assert html_to_text(html) == '<b>bold</b> & "x" &lt;'


def test_an_encoded_script_tag_is_text_not_code() -> None:
    html = "&lt;script&gt;alert(1)&lt;/script&gt;Hi"
    assert html_to_text(html) == "<script>alert(1)</script>Hi"


def test_broken_html_keeps_its_text() -> None:
    assert html_to_text("<p>Open paragraph <b>bold") == "Open paragraph bold"
    assert html_to_text("text</div></p> more <unknown attr=") == "text\n\nmore"


def test_line_break_tag_breaks_the_line_once() -> None:
    assert html_to_text("first<br/>second") == "first\nsecond"


def test_spaces_collapse_and_blank_lines_stay_at_one() -> None:
    html = "<p>  spaced \n   out  </p><p></p><p></p><p></p><p>next</p>"
    assert html_to_text(html) == "spaced out\n\nnext"


def test_no_text_gives_none() -> None:
    assert html_to_text("<script>x</script>   ") is None
    assert html_to_text("") is None


@pytest.mark.parametrize("raw", ["a\x00b", "a\ud800b"])
def test_characters_the_database_cannot_store_are_removed(raw: str) -> None:
    assert html_to_text(f"<p>{raw}</p>") == "ab"
