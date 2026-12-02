"""Tests de `infrastructure/linkedin/urls.py` con URLs ficticias."""

from urllib.parse import parse_qs, urlsplit

import pytest

from job_helper.infrastructure.linkedin.urls import (
    company_about_url,
    is_login_wall,
    job_id_from_url,
    job_url,
    with_workplace_filter,
)
from job_helper.shared.errors import PageStructureError

RESULTS = "https://www.linkedin.com/jobs/search/?keywords=python&location=Madrid"


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


@pytest.mark.parametrize(
    ("workplaces", "expected"),
    [
        (["on_site"], "1"),
        (["remote"], "2"),
        (["hybrid"], "3"),
        (["hybrid", "on_site"], "1,3"),
        (["remote", "hybrid", "on_site", "remote"], "1,2,3"),
    ],
)
def test_with_workplace_filter(workplaces: list[str], expected: str) -> None:
    url = with_workplace_filter(RESULTS, workplaces)
    assert _query(url)["f_WT"] == [expected]
    assert _query(url)["keywords"] == ["python"]
    assert _query(url)["location"] == ["Madrid"]
    assert urlsplit(url).path == "/jobs/search/"


def test_with_workplace_filter_replaces_previous_value() -> None:
    url = with_workplace_filter(RESULTS + "&f_WT=2&sortBy=DD", ["on_site"])
    query = _query(url)
    assert query["f_WT"] == ["1"]
    assert query["sortBy"] == ["DD"]
    assert url.count("f_WT") == 1


def test_with_workplace_filter_without_workplaces_drops_it() -> None:
    url = with_workplace_filter(RESULTS + "&f_WT=2", [])
    assert "f_WT" not in _query(url)
    assert _query(url)["keywords"] == ["python"]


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
    ],
)
def test_company_about_url(company_url: str) -> None:
    assert company_about_url(company_url) == "https://www.linkedin.com/company/acme/about/"
