"""Fields of an offer: salary, dates, links and text (CB-04, CB-05, CB-06, RNF-04)."""

from datetime import UTC, datetime

import pytest

from job_helper.infrastructure.sources.offer_fields import (
    one_line,
    read_iso_time,
    read_salary,
    read_unix_time,
    web_link,
)

MAX_AMOUNT = 9_999_999_999.99


@pytest.mark.parametrize(
    ("minimum", "maximum"),
    [(0, 10), (0.004, None), (None, MAX_AMOUNT), (MAX_AMOUNT, MAX_AMOUNT)],
)
def test_amounts_inside_the_limits_are_kept(minimum: object, maximum: object) -> None:
    salary = read_salary(minimum, maximum, "EUR", "year")
    assert salary.minimum == (round(minimum, 2) if minimum is not None else None)
    assert salary.maximum == (round(maximum, 2) if maximum is not None else None)


@pytest.mark.parametrize(
    "amount",
    [-1, 10_000_000_000, float("nan"), float("inf"), True, "50000", None],
)
def test_amount_outside_the_limits_is_left_out(amount: object) -> None:
    salary = read_salary(amount, 60_000, "EUR", "annual")
    assert salary.minimum is None
    assert salary.maximum == 60_000


def test_minimum_over_maximum_leaves_out_both() -> None:
    salary = read_salary(90_000, 60_000, "EUR", "annual")
    assert salary.minimum is None
    assert salary.maximum is None
    assert salary.currency is None


def test_currency_must_be_three_letters() -> None:
    assert read_salary(1, 2, "eur", None).currency == "EUR"
    assert read_salary(1, 2, "EURO", None).currency is None
    assert read_salary(1, 2, "US", None).currency is None


def test_unknown_period_is_left_out() -> None:
    assert read_salary(1, 2, None, "fortnight-ish").period is None
    assert read_salary(1, 2, None, "Yearly").period == "annual"


def test_without_amounts_currency_and_period_stay_empty() -> None:
    salary = read_salary(None, None, "EUR", "monthly")
    assert salary.minimum is None
    assert salary.maximum is None
    assert salary.currency is None
    assert salary.period is None


def test_unix_time_is_utc_and_invalid_is_none() -> None:
    assert read_unix_time(1_798_761_600) == datetime(2027, 1, 1, tzinfo=UTC)
    assert read_unix_time(True) is None
    assert read_unix_time("1798761600") is None
    assert read_unix_time(1e300) is None


def test_iso_time_without_zone_is_utc() -> None:
    assert read_iso_time("2027-01-01T10:00:00") == datetime(2027, 1, 1, 10, tzinfo=UTC)


def test_iso_time_with_zone_is_converted_to_utc() -> None:
    moment = read_iso_time("2027-01-01T12:00:00+02:00")
    assert moment == datetime(2027, 1, 1, 10, tzinfo=UTC)


@pytest.mark.parametrize("value", ["not a date", "2027-13-40", 20270101, None])
def test_invalid_iso_time_is_none(value: object) -> None:
    assert read_iso_time(value) is None


def test_web_link_is_kept_exactly() -> None:
    link = "https://example.com/apply?ref=a%20b&x=1#top"
    assert web_link(link) == link
    assert web_link("HTTP://example.com/Upper") == "HTTP://example.com/Upper"


@pytest.mark.parametrize(
    "value",
    ["ftp://example.com/x", "javascript:alert(1)", "example.com", "https://a.b\x00", 5],
)
def test_other_links_are_left_out(value: object) -> None:
    assert web_link(value) is None


def test_one_line_decodes_entities_once_and_collapses_spaces() -> None:
    assert one_line("  AT&amp;T   &amp;lt;  \n Dev ") == "AT&T &lt; Dev"


@pytest.mark.parametrize("value", ["", "   \n", None, 3])
def test_blank_text_is_none(value: object) -> None:
    assert one_line(value) is None


@pytest.mark.parametrize("value", ["http://", "https://", "https:///path", "https://  "])
def test_a_link_without_a_host_is_left_out(value: str) -> None:
    assert web_link(value) is None


@pytest.mark.parametrize(
    "value",
    ["https://[::1", "https://[invalid]/x", "https://user:pw@[::1/x"],
)
def test_a_link_that_cannot_be_parsed_is_left_out_without_error(value: str) -> None:
    assert web_link(value) is None


def test_a_valid_link_with_port_query_and_fragment_is_unchanged() -> None:
    link = "https://example.com:8443/apply?ref=a%20b&x=1#top"
    assert web_link(link) == link
    ipv6 = "https://[::1]:8080/apply?x=1#top"
    assert web_link(ipv6) == ipv6
