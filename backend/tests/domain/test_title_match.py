"""Title matching: which titles have all the words of a job title or synonym (RF-06)."""

import pytest

from job_helper.domain.offers.title_match import title_matches
from job_helper.domain.profiles.search_profile import JobTitle

PROFILE = (
    JobTitle(title="Backend Developer", synonyms=("Server Engineer", "Ingeniería de datos")),
    JobTitle(title="C++ Developer", synonyms=("C# Developer",)),
)


@pytest.mark.parametrize(
    "title",
    [
        "Backend Developer",
        "Developer, Backend",
        "Back-end developer",
        "Back end Developer",
        "BACKEND developer (remote)",
        "Senior Backend Developer/a",
        "Backend Developer(a)",
        "Server Engineer, EU",
        "Ingenieria de Datos",
        "Senior C++ developer",
        "Lead C# Developer",
    ],
)
def test_title_with_all_words_matches(title: str) -> None:
    assert title_matches(title, PROFILE)


@pytest.mark.parametrize(
    "title",
    [
        "Frontend Developer",
        "Backend Analyst",
        "Java Developer",
        "Engineer",
        "C Developer",
        "Senior Data Engineer",
    ],
)
def test_title_missing_a_word_does_not_match(title: str) -> None:
    assert not title_matches(title, PROFILE)


def test_java_is_not_javascript() -> None:
    profile = (JobTitle(title="Java", synonyms=()),)
    assert not title_matches("JavaScript Developer", profile)
    assert title_matches("Senior Java Developer", profile)


def test_c_is_not_c_plus_plus_or_c_sharp() -> None:
    profile = (JobTitle(title="C", synonyms=()),)
    assert not title_matches("C++ Developer", profile)
    assert not title_matches("C# Developer", profile)


def test_full_stack_spellings_match() -> None:
    profile = (JobTitle(title="Full Stack Developer", synonyms=()),)
    assert title_matches("Fullstack developer", profile)
    assert title_matches("full-stack developer", profile)


def test_front_end_spellings_match() -> None:
    profile = (JobTitle(title="Front end Developer", synonyms=()),)
    assert title_matches("Frontend Developer", profile)
    assert title_matches("Front-end developer", profile)


def test_a_term_without_words_matches_nothing() -> None:
    assert not title_matches("Developer", (JobTitle(title=" / ", synonyms=()),))


def test_no_job_titles_matches_nothing() -> None:
    assert not title_matches("Backend Developer", ())
