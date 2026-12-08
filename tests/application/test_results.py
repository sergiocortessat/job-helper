import pytest

from job_helper.application.results import SCORE_NAMES, RelatedOffer, similar_line
from job_helper.domain import models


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


def test_score_names_reexported_from_domain():
    assert SCORE_NAMES is models.SCORE_NAMES
