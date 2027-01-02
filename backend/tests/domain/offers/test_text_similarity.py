"""How alike two texts of an offer are (RF-17): `2 x common / (words + words)`."""

from job_helper.domain.offers.text_similarity import (
    MIN_TEXT_SIMILARITY,
    text_similarity,
)

# 100 fictional words. Changing k of them leaves 100 - k words in common.
BASE = " ".join(f"skill{number}" for number in range(100))


def _changed(count: int) -> str:
    words = BASE.split()
    for index in range(count):
        words[index] = f"other{index}"
    return " ".join(words)


def test_the_limit_is_ninety_five_hundredths() -> None:
    assert MIN_TEXT_SIMILARITY == 0.95


def test_just_under_the_limit_is_not_the_same_job() -> None:
    # 94 words in common of 100 each: 0.94.
    assert text_similarity(BASE, _changed(6)) == 0.94
    assert text_similarity(BASE, _changed(6)) < MIN_TEXT_SIMILARITY


def test_just_over_the_limit_is_the_same_job() -> None:
    # 95 words in common of 100 each: exactly the limit, which counts.
    assert text_similarity(BASE, _changed(5)) == 0.95
    assert text_similarity(BASE, _changed(5)) >= MIN_TEXT_SIMILARITY


def test_the_order_of_the_words_does_not_matter() -> None:
    reversed_text = " ".join(reversed(BASE.split()))

    assert text_similarity(BASE, reversed_text) == 1.0


def test_capitals_and_accents_do_not_matter() -> None:
    assert text_similarity("Café Bogotá Example", "cafe bogota example") == 1.0


def test_a_text_without_words_is_never_similar() -> None:
    assert text_similarity(None, BASE) == 0.0
    assert text_similarity("   ", "   ") == 0.0
    assert text_similarity("", "") == 0.0
