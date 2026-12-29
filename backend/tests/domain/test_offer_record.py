from datetime import datetime

import pytest
from pydantic import ValidationError

from job_helper.domain.models import OfferRecord

SEEN_AT = datetime(2026, 12, 1, 9, 0)


def test_offer_record_optional_fields_default_to_none():
    record = OfferRecord(job_id="1", state="seen", first_seen=SEEN_AT)

    assert record.marked_at is None
    assert record.score is None
    assert record.excluded_rule is None
    assert record.title is None
    assert record.company is None
    assert record.url is None


@pytest.mark.parametrize("state", ["seen", "discarded", "scored", "applied", "rejected"])
def test_offer_record_accepts_the_five_states(state):
    assert OfferRecord(job_id="1", state=state, first_seen=SEEN_AT).state == state


def test_offer_record_rejects_unknown_state():
    with pytest.raises(ValidationError):
        OfferRecord(job_id="1", state="reopened", first_seen=SEEN_AT)


def test_offer_record_is_frozen():
    record = OfferRecord(job_id="1", state="seen", first_seen=SEEN_AT)

    with pytest.raises(ValidationError):
        record.state = "applied"


def test_offer_record_keeps_all_fields():
    marked = datetime(2026, 12, 2, 10, 0)
    record = OfferRecord(
        job_id="1",
        state="applied",
        first_seen=SEEN_AT,
        marked_at=marked,
        score=7.5,
        excluded_rule=None,
        title="Backend",
        company="Acme",
        url="https://www.linkedin.com/jobs/view/1/",
    )

    assert record.marked_at == marked
    assert record.score == 7.5
    assert record.title == "Backend"
    assert record.company == "Acme"
