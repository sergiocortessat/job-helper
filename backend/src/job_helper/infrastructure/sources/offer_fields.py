"""Reads the fields of an offer. A value that cannot be kept becomes `None`."""

import html
import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from urllib.parse import urlsplit

from job_helper.domain.offers.offer import SALARY_PERIODS, SalaryPeriod

# Postgres stores neither NUL nor half of a surrogate pair.
_UNSTORABLE = re.compile(r"[\x00\ud800-\udfff]")
_WEB_LINK = re.compile(r"https?://", re.IGNORECASE)
_CURRENCY = re.compile(r"[A-Z]{3}")
# The largest amount that fits the salary columns.
_MAX_AMOUNT = 9_999_999_999.99
_PERIOD_WORDS: Mapping[str, SalaryPeriod] = {
    **{period: period for period in SALARY_PERIODS},
    "yearly": "annual",
}


@dataclass(frozen=True)
class Salary:
    """The salary of an offer. Without amounts, every field is `None`."""

    minimum: float | None = None
    maximum: float | None = None
    currency: str | None = None
    period: SalaryPeriod | None = None


def remove_unstorable(text: str) -> str:
    """Take out the characters that the database cannot store."""
    return _UNSTORABLE.sub("", text)


def one_line(value: object) -> str | None:
    """A short text on one line, with its entities decoded, or `None` if there is none."""
    if not isinstance(value, str):
        return None
    text = " ".join(remove_unstorable(html.unescape(value)).split())
    return text or None


def joined_line(value: object) -> str | None:
    """A text, or a list of texts joined with commas, or `None` if there is none."""
    items = value if isinstance(value, list) else [value]
    return ", ".join(text for item in items if (text := one_line(item))) or None


def read_unix_time(value: object) -> datetime | None:
    """A time given in seconds since 1970, or `None` if it is not one."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        return datetime.fromtimestamp(value, UTC)
    except (ValueError, OverflowError, OSError):
        return None


def read_iso_time(value: object) -> datetime | None:
    """A time in ISO 8601, in UTC, or `None` if it is not one. Without a zone it is UTC."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value.strip())
        if moment.tzinfo is None:
            return moment.replace(tzinfo=UTC)
        return moment.astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def web_link(value: object) -> str | None:
    """The link exactly as it was received, or `None` if it is not a web page link.

    It needs `http` or `https` and a host.
    """
    if not isinstance(value, str) or not _WEB_LINK.match(value) or _UNSTORABLE.search(value):
        return None
    try:
        parts = urlsplit(value)
        host = parts.hostname
    except ValueError:
        return None
    if not host or any(character.isspace() for character in parts.netloc):
        return None
    return value


def read_salary(minimum: object, maximum: object, currency: object, period: object) -> Salary:
    """Keep the parts of a salary that make sense."""
    low = _amount(minimum)
    high = _amount(maximum)
    if low is not None and high is not None and low > high:
        return Salary()
    if low is None and high is None:
        return Salary()

    code = (one_line(currency) or "").upper()
    word = (one_line(period) or "").lower()
    return Salary(
        minimum=low,
        maximum=high,
        currency=code if _CURRENCY.fullmatch(code) else None,
        period=_PERIOD_WORDS.get(word),
    )


def _amount(value: object) -> float | None:
    # `True` is an `int` in Python, but not an amount.
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    # This also leaves out NaN and infinity.
    if not 0 <= value <= _MAX_AMOUNT:
        return None
    return round(float(value), 2)
