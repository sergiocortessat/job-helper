"""Tests de `infrastructure/linkedin/risk.py` con URLs y títulos ficticios."""

import pytest

from job_helper.infrastructure.linkedin.risk import detect_risk

_FEED = "https://www.linkedin.com/feed/"


@pytest.mark.parametrize(
    ("url", "title", "signal"),
    [
        ("https://www.linkedin.com/checkpoint/challenge/abc", "LinkedIn", "checkpoint"),
        (_FEED, "Security Verification | LinkedIn", "security_verification"),
        (_FEED, "Please solve this CAPTCHA", "captcha"),
        (_FEED, "Unusual Activity | LinkedIn", "unusual_activity"),
        (_FEED, "Your account is restricted", "restricted"),
    ],
)
def test_detect_risk_by_signal(url: str, title: str, signal: str) -> None:
    assert detect_risk(url, title) == signal


@pytest.mark.parametrize(
    ("url", "title"),
    [
        (_FEED, "Feed | LinkedIn"),
        ("https://www.linkedin.com/jobs/search/?keywords=captcha", "Jobs | LinkedIn"),
        ("https://www.linkedin.com/login", "Sign in | LinkedIn"),
        ("https://www.linkedin.com/authwall?trk=x", "Join LinkedIn"),
        ("https://www.linkedin.com/uas/login", ""),
    ],
)
def test_detect_risk_none_without_signal(url: str, title: str) -> None:
    assert detect_risk(url, title) is None


def test_detect_risk_url_wins_over_title() -> None:
    url = "https://www.linkedin.com/checkpoint/lg/login"

    assert detect_risk(url, "Unusual Activity | LinkedIn") == "checkpoint"


def test_detect_risk_title_order_is_deterministic() -> None:
    title = "Restricted: unusual activity and captcha"

    assert detect_risk(_FEED, title) == "captcha"


def test_detect_risk_ignores_query_in_url() -> None:
    url = "https://www.linkedin.com/jobs/search/?next=/checkpoint/challenge"

    assert detect_risk(url, "Jobs") is None
