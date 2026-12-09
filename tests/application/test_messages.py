import pytest

from job_helper.application.daily_result import RunWarning
from job_helper.application.messages import similar_line, warning_lines
from job_helper.application.offer_results import RelatedOffer


def test_similar_line_for_applied_offer():
    similar = RelatedOffer(
        job_id="1", title="Backend Dev", company="Acme", state="applied", score=0.8567
    )
    assert similar_line(similar) == "Parecida a: Backend Dev (aplicada, 0,85)"


def test_similar_line_for_rejected_offer():
    similar = RelatedOffer(
        job_id="2", title="Data Dev", company="Acme", state="rejected", score=0.91
    )
    assert similar_line(similar) == "Parecida a: Data Dev (rechazada, 0,91)"


def test_similar_line_leaves_pipes_and_newlines_to_the_caller():
    similar = RelatedOffer(job_id="3", title="A | B\nC", company="Acme", state="applied", score=0.9)
    assert similar_line(similar) == "Parecida a: A | B\nC (aplicada, 0,90)"


def test_similar_line_with_other_state_fails_with_key_error():
    similar = RelatedOffer(job_id="4", title="Dev", company="Acme", state="scored", score=0.9)
    with pytest.raises(KeyError):
        similar_line(similar)


def test_memory_unavailable_warning_has_text():
    lines = warning_lines([RunWarning("memory_unavailable", "memoria", ())])

    assert any("Memoria semántica no disponible" in line for line in lines)
