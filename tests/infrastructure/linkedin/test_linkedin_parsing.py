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


def _detail(**overrides: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "description": "Build services.",
        "insights": ["Python Developer", "Remote", "Full-time", "Mid-Senior level", "€40K/yr"],
        "company_facts": [
            "Acme",
            "1,200 followers",
            "Software Development",
            "51-200 employees",
            "40 on LinkedIn",
        ],
        "flags": ["Madrid", "2 days ago", "Over 100 applicants"],
        "company_url": None,
    }
    raw.update(overrides)
    return raw


def test_parse_detail() -> None:
    detail = parse_detail(_posting(), _detail())
    assert detail.description == "Build services."
    assert detail.seniority == "Mid-Senior level"
    assert detail.contract_type == "Full-time"
    assert detail.sector == "Software Development"
    assert detail.salary_text == "€40K/yr"
    assert detail.title == "Python Developer"
    assert detail.workplace == "hybrid"


@pytest.mark.parametrize(
    "salary", ["$120K/yr - $150K/yr", "40K-50K EUR", "PLN 20,000 per month", "£30/hr"]
)
def test_parse_detail_salary_formats(salary: str) -> None:
    detail = parse_detail(_posting(), _detail(insights=["Full-time", salary]))
    assert detail.salary_text == salary


def test_parse_detail_workplace_from_insights_when_card_has_none() -> None:
    plain = _posting(location="Madrid, Spain")
    assert plain.workplace == ""
    assert parse_detail(plain, _detail()).workplace == "remote"


def test_parse_detail_internship_is_level_and_contract() -> None:
    detail = parse_detail(_posting(), _detail(insights=["Internship"]))
    assert detail.seniority == "Internship"
    assert detail.contract_type == "Internship"


def test_parse_detail_sector_skips_counts() -> None:
    facts = ["Acme", "9 followers", "120 employees", "Banking"]
    assert parse_detail(_posting(), _detail(company_facts=facts)).sector == "Banking"


def test_parse_detail_missing_data_is_none() -> None:
    detail = parse_detail(_posting(), {"description": "Text", "flags": []})
    assert detail.description == "Text"
    assert detail.seniority is None
    assert detail.contract_type is None
    assert detail.sector is None
    assert detail.salary_text is None


@pytest.mark.parametrize("description", [None, "", "  "])
def test_parse_detail_without_description_raises(description: str | None) -> None:
    with pytest.raises(PageStructureError) as error:
        parse_detail(_posting(), {"description": description})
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


def test_parse_company_new_about_page_lines() -> None:
    labels = [
        "Acme",
        "Verified page",
        "August 22, 2025",
        "Company size",
        "51-200 employees",
        "Founded",
        "2020",
    ]
    signals = parse_company({"labels": labels})
    assert signals.verified is True
    assert signals.employee_range == "51-200"
    assert signals.founded_year == 2020


def test_parse_company_founded_without_year_after_it() -> None:
    signals = parse_company({"labels": ["Founded", "Privately Held"]})
    assert signals.founded_year is None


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
