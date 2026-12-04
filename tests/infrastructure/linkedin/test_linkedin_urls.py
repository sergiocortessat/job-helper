"""Tests de `infrastructure/linkedin/urls.py` con URLs ficticias."""

import re
from urllib.parse import parse_qs, urlsplit

import pytest

from job_helper.infrastructure.linkedin.urls import (
    RESULTS_URL,
    company_about_url,
    is_login_wall,
    job_id_from_url,
    job_url,
    search_text,
    strip_query,
    with_search_filters,
)
from job_helper.shared.errors import PageStructureError


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


RESULTS = "https://www.linkedin.com/jobs/search-results/?currentJobId=77&keywords=python%20remote"


@pytest.mark.parametrize(
    ("workplaces", "expected"),
    [
        ([], "Backend Python"),
        (["remote"], "Backend Python remote"),
        (["hybrid"], "Backend Python hybrid"),
        (["on_site"], "Backend Python on-site"),
        (["remote", "hybrid"], "Backend Python remote or hybrid"),
        (["hybrid", "remote", "hybrid"], "Backend Python hybrid or remote"),
    ],
)
def test_search_text_writes_workplaces(workplaces: list[str], expected: str) -> None:
    assert search_text("Backend Python", workplaces) == expected


def test_with_search_filters_sets_text_geo_id_and_drops_current_job() -> None:
    url = with_search_filters(RESULTS + "&sortBy=DD", "python remote or hybrid", 105646813)
    query = _query(url)
    assert query["geoId"] == ["105646813"]
    assert query["keywords"] == ["python remote or hybrid"]
    assert query["sortBy"] == ["DD"]
    assert "currentJobId" not in query
    assert urlsplit(url).path == "/jobs/search-results/"
    assert "keywords=python%20remote%20or%20hybrid" in url


def test_with_search_filters_when_linkedin_leaves_no_keywords() -> None:
    url = with_search_filters(
        "https://www.linkedin.com/jobs/search-results/?origin=JOBS_HOME_SEARCH_BUTTON",
        "Backend Python remote",
        91000000,
    )
    assert _query(url) == {
        "origin": ["JOBS_HOME_SEARCH_BUTTON"],
        "keywords": ["Backend Python remote"],
        "geoId": ["91000000"],
    }


def test_with_search_filters_replaces_previous_values() -> None:
    url = with_search_filters(RESULTS + "&geoId=100876405", "go", 91000000)
    assert _query(url)["geoId"] == ["91000000"]
    assert _query(url)["keywords"] == ["go"]
    assert url.count("geoId") == 1
    assert url.count("keywords") == 1


def test_with_search_filters_without_posted_within_days_has_no_f_tpr() -> None:
    url = with_search_filters(RESULTS, "go", 91000000)
    assert "f_TPR" not in _query(url)
    url = with_search_filters(RESULTS, "go", 91000000, None)
    assert "f_TPR" not in _query(url)


@pytest.mark.parametrize(("days", "seconds"), [(1, "r86400"), (3, "r259200"), (7, "r604800")])
def test_with_search_filters_adds_f_tpr_in_seconds(days: int, seconds: str) -> None:
    url = with_search_filters(RESULTS + "&sortBy=DD", "go", 91000000, days)
    query = _query(url)
    assert query["f_TPR"] == [seconds]
    assert url.count("f_TPR") == 1
    assert query["sortBy"] == ["DD"]
    assert query["keywords"] == ["go"]
    assert query["geoId"] == ["91000000"]
    assert "currentJobId" not in query


def test_with_search_filters_replaces_or_drops_previous_f_tpr() -> None:
    previous = RESULTS + "&f_TPR=r86400&sortBy=DD"
    replaced = with_search_filters(previous, "go", 91000000, 3)
    assert _query(replaced)["f_TPR"] == ["r259200"]
    assert replaced.count("f_TPR") == 1
    assert _query(replaced)["sortBy"] == ["DD"]
    dropped = with_search_filters(previous, "go", 91000000)
    assert "f_TPR" not in _query(dropped)
    assert _query(dropped)["sortBy"] == ["DD"]


@pytest.mark.parametrize(
    ("url", "matches"),
    [
        ("https://www.linkedin.com/jobs/search-results/?keywords=x", True),
        ("https://www.linkedin.com/jobs/search/?keywords=x", True),
        ("https://www.linkedin.com/jobs/search-results?keywords=x", True),
        ("https://www.linkedin.com/jobs/", False),
        ("https://www.linkedin.com/jobs/searching/", False),
    ],
)
def test_results_url_pattern(url: str, matches: bool) -> None:
    assert isinstance(RESULTS_URL, re.Pattern)
    assert (RESULTS_URL.search(url) is not None) is matches


def test_job_id_and_url() -> None:
    assert job_url("123456") == "https://www.linkedin.com/jobs/view/123456/"
    assert job_id_from_url(job_url("123456")) == "123456"
    assert job_id_from_url("https://www.linkedin.com/jobs/view/123456") == "123456"
    assert job_id_from_url("https://www.linkedin.com/jobs/view/data-engineer-at-acme-98765/") == (
        "98765"
    )
    assert job_id_from_url("https://www.linkedin.com/jobs/search/?currentJobId=555&x=1") == "555"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com/jobs/search/?keywords=python",
        "https://www.linkedin.com/jobs/",
        "https://www.linkedin.com/jobs/search/?currentJobId=abc",
    ],
)
def test_job_id_from_url_without_id_raises(url: str) -> None:
    with pytest.raises(PageStructureError) as error:
        job_id_from_url(url)
    assert error.value.details[0].field == "job_id"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com/login",
        "https://www.linkedin.com/login?session_redirect=x",
        "https://www.linkedin.com/authwall?trk=foo",
        "https://www.linkedin.com/checkpoint/challenge/abc",
        "https://www.linkedin.com/uas/login",
        "https://www.linkedin.com/signup",
    ],
)
def test_is_login_wall(url: str) -> None:
    assert is_login_wall(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "https://www.linkedin.com/jobs/",
        "https://www.linkedin.com/jobs/search/?keywords=login",
        "https://www.linkedin.com/jobs/view/123/",
        "https://www.linkedin.com/company/acme/about/",
    ],
)
def test_is_not_login_wall(url: str) -> None:
    assert is_login_wall(url) is False


@pytest.mark.parametrize(
    "company_url",
    [
        "https://www.linkedin.com/company/acme",
        "https://www.linkedin.com/company/acme/",
        "https://www.linkedin.com/company/acme/about/",
        "https://www.linkedin.com/company/acme/?trk=x#frag",
        "https://www.linkedin.com/company/acme/life/",
        "https://www.linkedin.com/company/acme/jobs/?trk=x",
    ],
)
def test_company_about_url(company_url: str) -> None:
    assert company_about_url(company_url) == "https://www.linkedin.com/company/acme/about/"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            "https://www.linkedin.com/jobs/search/?keywords=python&f_TPR=r86400#top",
            "https://www.linkedin.com/jobs/search/",
        ),
        (
            "https://www.linkedin.com/jobs/view/123/",
            "https://www.linkedin.com/jobs/view/123/",
        ),
        (
            "https://www.linkedin.com/checkpoint/challenge?token=x",
            "https://www.linkedin.com/checkpoint/challenge",
        ),
    ],
)
def test_strip_query(url: str, expected: str) -> None:
    assert strip_query(url) == expected
