"""Turns the HTML of a description into plain text."""

import re
from html.parser import HTMLParser

from job_helper.infrastructure.sources.offer_fields import remove_unstorable

_BLOCK_TAGS = frozenset("p div br hr h1 h2 h3 h4 h5 h6 ul ol li blockquote tr table".split())
# Tags without a closing pair: `<br/>` must break the line only once.
_EMPTY_TAGS = frozenset(("br", "hr"))
_HIDDEN_TAGS = frozenset(("script", "style"))
_EXTRA_BLANK_LINES = re.compile(r"\n{3,}")


def html_to_text(html: str) -> str | None:
    """The text of the HTML, with its paragraphs and list items, or `None` if it has none.

    It reads the HTML once, so a tag written as entities stays as text.
    """
    parser = _TextParser()
    parser.feed(html)
    parser.close()
    lines = (" ".join(line.split()) for line in "".join(parser.pieces).split("\n"))
    text = _EXTRA_BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()
    return remove_unstorable(text) or None


class _TextParser(HTMLParser):
    """Collects the text, with a line break around each block."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pieces: list[str] = []
        self._is_hidden = False
        self._needs_bullet = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _HIDDEN_TAGS:
            self._is_hidden = True
        if tag in _BLOCK_TAGS:
            self.pieces.append("\n")
        if tag == "li":
            # Written before the first text, which may be inside a paragraph.
            self._needs_bullet = True

    def handle_endtag(self, tag: str) -> None:
        if tag in _HIDDEN_TAGS:
            self._is_hidden = False
        # The end of a list item adds nothing, so the items stay on consecutive lines.
        if tag in _BLOCK_TAGS - _EMPTY_TAGS - {"li"}:
            self.pieces.append("\n")

    def handle_data(self, data: str) -> None:
        if self._is_hidden:
            return
        # A line break in the HTML source is only a space.
        text = re.sub(r"\s+", " ", data)
        if self._needs_bullet and text.strip():
            self.pieces.append("- ")
            self._needs_bullet = False
        self.pieces.append(text)
