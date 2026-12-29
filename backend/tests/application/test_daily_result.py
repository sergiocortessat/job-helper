from job_helper.application.daily_result import SCORE_NAMES
from job_helper.domain import models


def test_score_names_reexported_from_domain():
    assert SCORE_NAMES is models.SCORE_NAMES
