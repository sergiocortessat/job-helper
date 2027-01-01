"""Says whether the title of an offer is one of the job titles of a search profile."""

import re

from job_helper.domain.profiles.search_profile import JobTitle
from job_helper.shared.text import normalize

# An ending for the other gender, stuck to a word: "desarrollador/a", "ingeniero(a)".
_GENDER_ENDING = re.compile(r"(?<=\w)(?:/(?:a|o|as|os|ra)(?!\w)|\((?:a|o|as|os|ra)\))")
# "back end", "back-end" and "backend" are the same word.
_SPLIT_END = re.compile(r"\b(back|front)[\s-]+end\b")
_SPLIT_STACK = re.compile(r"\bfull[\s-]+stack\b")
# `+` and `#` stay at the end of a word, so "c++" and "c#" are not "c".
_WORD = re.compile(r"[^\W_]+[+#]*")


def title_matches(title: str, job_titles: tuple[JobTitle, ...]) -> bool:
    """Say whether `title` has all the words of some job title or synonym, in any order."""
    title_words = _words(title)
    for job in job_titles:
        for term in (job.title, *job.synonyms):
            term_words = _words(term)
            if term_words and term_words <= title_words:
                return True
    return False


def _words(text: str) -> set[str]:
    """The words of a text, written the same way for titles and terms."""
    text = _GENDER_ENDING.sub("", normalize(text))
    text = _SPLIT_END.sub(r"\1end", text)
    text = _SPLIT_STACK.sub("fullstack", text)
    return set(_WORD.findall(text))
