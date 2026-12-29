from datetime import UTC, datetime, timedelta, timezone

from job_helper.shared.dates import is_before, parse_moment


def test_is_before_treats_naive_values_as_local_time():
    local_noon = datetime(2026, 6, 1, 12, 0).astimezone()

    assert not is_before(datetime(2026, 6, 1, 12, 0), local_noon)
    assert is_before(datetime(2026, 6, 1, 11, 59), local_noon)
    assert not is_before(datetime(2026, 6, 1, 12, 1), local_noon)


def test_is_before_with_zones_is_strict():
    cutoff = datetime(2026, 1, 1, 12, 0, tzinfo=timezone(timedelta(hours=2)))

    assert not is_before(datetime(2026, 1, 1, 10, 0, tzinfo=UTC), cutoff)
    assert is_before(datetime(2026, 1, 1, 9, 59, tzinfo=UTC), cutoff)


def test_is_before_accepts_naive_cutoff_without_error():
    cutoff = datetime(2026, 6, 1, 12, 0)

    assert is_before(datetime(2026, 1, 1, 0, 0, tzinfo=UTC), cutoff)
    assert not is_before(datetime(2027, 1, 1, 0, 0, tzinfo=UTC), cutoff)


def test_parse_moment_reads_iso_text_with_and_without_zone():
    assert parse_moment("2026-01-02T03:04:05+00:00") == datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    assert parse_moment("2026-01-02T03:04:05") == datetime(2026, 1, 2, 3, 4, 5)


def test_parse_moment_rejects_non_text_and_invalid_text():
    assert parse_moment(None) is None
    assert parse_moment(42) is None
    assert parse_moment(datetime(2026, 1, 2)) is None
    assert parse_moment("ayer") is None
    assert parse_moment("2026-13-40") is None
    assert parse_moment("") is None
