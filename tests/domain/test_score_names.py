from job_helper.domain.models import SCORE_NAMES, SubScores
from job_helper.infrastructure.shortlist_files import _SCORE_LABELS as WRITER_LABELS
from job_helper.presentation.shortlist_view import _SCORE_LABELS as VIEW_LABELS


def test_score_names_match_subscores_fields():
    fields = set(SubScores.model_fields) - {"reasons", "uncited"}
    assert set(SCORE_NAMES) == fields
    assert len(SCORE_NAMES) == len(fields)
    assert all(isinstance(name, str) for name in SCORE_NAMES)


def test_view_labels_cover_every_score():
    assert set(VIEW_LABELS) == set(SCORE_NAMES)


def test_writer_labels_cover_every_score():
    assert set(WRITER_LABELS) == set(SCORE_NAMES)
