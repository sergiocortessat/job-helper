"""Tests de `infrastructure/linkedin/parsing.py` con dicts ficticios."""

from typing import Any

import pytest

from job_helper.domain.models import JobPosting
from job_helper.infrastructure.linkedin.parsing import parse_card, parse_company, parse_detail
from job_helper.shared.errors import PageStructureError


def _card(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "job_id": "4001",
        "title": "Python Developer",
        "company": "Acme",
        "company_url": "https://www.linkedin.com/company/acme/",
        "location": "Madrid, Spain (Hybrid)",
        "workplace": None,
        "flags": ["Reposted 2 days ago"],
    }
    raw.update(overrides)
    return raw


def _posting(**overrides: Any) -> JobPosting:
    return parse_card(_card(**overrides))


def test_parse_card() -> None:
    posting = parse_card(_card())
    assert posting.job_id == "4001"
    assert posting.title == "Python Developer"
    assert posting.company == "Acme"
    assert posting.workplace == "hybrid"
    assert posting.location == "Madrid, Spain"
    assert posting.is_repost is True
    assert posting.company_url == "https://www.linkedin.com/company/acme/"
    assert posting.url == "https://www.linkedin.com/jobs/view/4001/"
    assert posting.description is None


def test_parse_card_without_workplace_label() -> None:
    posting = parse_card(_card(location="Madrid, Spain", flags=[]))
    assert posting.workplace == ""
    assert posting.location == "Madrid, Spain"
    assert posting.is_repost is False


def test_parse_card_unknown_label_stays_in_location() -> None:
    posting = parse_card(_card(location="Madrid (Centro)"))
    assert posting.workplace == ""
    assert posting.location == "Madrid (Centro)"


def test_parse_card_workplace_key_wins() -> None:
    posting = parse_card(_card(location="Madrid, Spain", workplace="Remote"))
    assert posting.workplace == "remote"


def test_parse_card_missing_location_is_empty() -> None:
    posting = parse_card(_card(location=None))
    assert posting.location == ""
    assert posting.workplace == ""
    assert posting.company_url is not None


@pytest.mark.parametrize("field", ["job_id", "title", "company"])
@pytest.mark.parametrize("empty", [None, "", "   "])
def test_parse_card_missing_field(field: str, empty: str | None) -> None:
    with pytest.raises(PageStructureError) as error:
        parse_card(_card(**{field: empty}))
    assert [detail.field for detail in error.value.details] == [field]


def test_parse_card_reports_every_missing_field() -> None:
    with pytest.raises(PageStructureError) as error:
        parse_card({"job_id": None, "title": None, "company": "Acme"})
    assert [detail.field for detail in error.value.details] == ["job_id", "title"]


def test_parse_detail() -> None:
    raw = {
        "description": "Build services.",
        "criteria": {
            "Seniority level": "Mid-Senior level",
            "Employment type": "Full-time",
            "Industries": "Software Development",
        },
        "salary": "40K-50K EUR",
        "flags": [],
        "company_url": None,
    }
    detail = parse_detail(_posting(), raw)
    assert detail.description == "Build services."
    assert detail.seniority == "Mid-Senior level"
    assert detail.contract_type == "Full-time"
    assert detail.sector == "Software Development"
    assert detail.salary_text == "40K-50K EUR"
    assert detail.title == "Python Developer"


def test_parse_detail_missing_data_is_none() -> None:
    detail = parse_detail(_posting(), {"description": "Text", "criteria": {}, "flags": []})
    assert detail.description == "Text"
    assert detail.seniority is None
    assert detail.contract_type is None
    assert detail.sector is None
    assert detail.salary_text is None


@pytest.mark.parametrize("description", [None, "", "  "])
def test_parse_detail_without_description_raises(description: str | None) -> None:
    with pytest.raises(PageStructureError) as error:
        parse_detail(_posting(), {"description": description, "criteria": {}})
    assert error.value.details[0].field == "description"


def test_parse_detail_repost_from_either_phase() -> None:
    card_repost = _posting()
    assert parse_detail(card_repost, {"description": "x", "flags": []}).is_repost is True
    plain = _posting(flags=[])
    assert parse_detail(plain, {"description": "x", "flags": ["Reposted 1 week ago"]}).is_repost
    assert parse_detail(plain, {"description": "x", "flags": ["Be an early applicant"]}) == (
        plain.model_copy(update={"description": "x"})
    )


def test_parse_detail_company_url_fallback() -> None:
    without = _posting(company_url=None)
    other = "https://www.linkedin.com/company/other/"
    assert parse_detail(without, {"description": "x", "company_url": other}).company_url == other
    kept = parse_detail(_posting(), {"description": "x", "company_url": other})
    assert kept.company_url == "https://www.linkedin.com/company/acme/"


def test_parse_company() -> None:
    signals = parse_company({"labels": ["Verified", "51-200 employees", "Founded 2012"]})
    assert signals.verified is True
    assert signals.employee_range == "51-200"
    assert signals.founded_year == 2012


def test_parse_company_without_verified_mark() -> None:
    signals = parse_company({"labels": ["1,001-5,000 employees", "Founded 1999"]})
    assert signals.verified is False
    assert signals.employee_range == "1,001-5,000"
    assert signals.founded_year == 1999


def test_parse_company_open_ended_range_and_no_data() -> None:
    assert parse_company({"labels": ["10,001+ employees"]}).employee_range == "10,001+"
    empty = parse_company({"labels": []})
    assert empty.verified is False
    assert empty.employee_range is None
    assert empty.founded_year is None


def test_parse_company_without_about_section_raises() -> None:
    with pytest.raises(PageStructureError) as error:
        parse_company(None)
    assert error.value.details[0].field == "about"
