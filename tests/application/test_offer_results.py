from datetime import datetime

from job_helper.application.offer_results import OfferSummary, to_summary
from job_helper.domain.models import OfferRecord

SEEN_AT = datetime(2026, 12, 1, 9, 0)
MARKED_AT = datetime(2026, 12, 2, 10, 0)


def test_to_summary_copies_every_field():
    record = OfferRecord(
        job_id="123",
        state="applied",
        first_seen=SEEN_AT,
        marked_at=MARKED_AT,
        score=82.5,
        excluded_rule="rule",
        title="Python Dev",
        company="Acme",
        url="https://example.com/job",
    )

    assert to_summary(record) == OfferSummary(
        job_id="123",
        state="applied",
        first_seen=SEEN_AT,
        marked_at=MARKED_AT,
        score=82.5,
        excluded_rule="rule",
        title="Python Dev",
        company="Acme",
        url="https://example.com/job",
    )


def test_to_summary_keeps_optional_fields_as_none():
    summary = to_summary(OfferRecord(job_id="1", state="seen", first_seen=SEEN_AT))

    assert summary == OfferSummary(job_id="1", state="seen", first_seen=SEEN_AT)
    assert summary.marked_at is None
    assert summary.score is None
    assert summary.excluded_rule is None
    assert summary.title is None
    assert summary.company is None
    assert summary.url is None


def test_offer_summary_has_the_same_fields_as_offer_record():
    assert list(OfferSummary.__dataclass_fields__) == list(OfferRecord.model_fields)
