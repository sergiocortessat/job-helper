"""Each language has an ISO 639-1 code, and the command-line tool keeps its names."""

from job_helper.domain.languages import (
    LANGUAGE_CODES,
    LANGUAGES,
    accepted_names,
    find_language,
    is_known_language,
)


def test_every_language_has_a_distinct_two_letter_code():
    codes = [language.code for language in LANGUAGES]

    assert len(set(codes)) == len(codes)
    assert all(len(code) == 2 and code.islower() for code in codes)
    assert LANGUAGE_CODES == frozenset(codes)


def test_the_codes_of_the_spec_are_there():
    assert {"es", "en", "de", "pl"} <= LANGUAGE_CODES


def test_names_still_resolve_in_spanish_and_english_whatever_the_capitals():
    assert find_language("Alemán") == find_language("german")
    assert find_language("POLACO").code == "pl"
    assert is_known_language("inglés")


def test_accepting_one_name_accepts_both_names_of_the_language():
    assert accepted_names(["polaco"]) == frozenset({"polaco", "polish"})
    assert accepted_names(["english"]) == frozenset({"inglés", "english"})


def test_an_unknown_name_is_ignored_as_before():
    assert accepted_names(["klingon"]) == frozenset()
    assert find_language("klingon") is None
