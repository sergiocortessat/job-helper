"""Says how much two texts of an offer are alike, by the words they share."""

from collections import Counter

from job_helper.domain.offers.title_match import WORD
from job_helper.shared.text import normalize

# Two ads are the same job only from this similarity. 53 real ads of one job go from 0.979
# to 1.0 against their most common text, so this leaves a margin. The title has to match
# too: real jobs of different levels at one company reach 0.998.
MIN_TEXT_SIMILARITY = 0.95


def count_words(text: str | None) -> Counter[str]:
    """Each word of the text and how many times it is there, without capitals or accents."""
    return Counter(WORD.findall(normalize(text or "")))


def word_similarity(first: Counter[str], second: Counter[str]) -> float:
    """From 0 to 1, whatever the order of the words. A text without words gives 0."""
    first_total, second_total = first.total(), second.total()
    if not first_total or not second_total:
        return 0.0
    return 2 * (first & second).total() / (first_total + second_total)


def text_similarity(first: str | None, second: str | None) -> float:
    return word_similarity(count_words(first), count_words(second))
