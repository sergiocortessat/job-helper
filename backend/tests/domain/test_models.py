from job_helper.domain.models import JobPosting

BASE = {
    "job_id": "1",
    "title": "Backend",
    "company": "Acme",
    "location": "Madrid",
    "workplace": "remote",
    "is_repost": False,
    "url": "https://www.linkedin.com/jobs/view/1/",
}


def test_job_posting_company_url_optional():
    without = JobPosting(**BASE)
    with_url = JobPosting(**BASE, company_url="https://www.linkedin.com/company/acme/")

    assert without.company_url is None
    assert with_url.company_url == "https://www.linkedin.com/company/acme/"


def test_job_posting_employee_range_defaults_to_none():
    assert JobPosting(**BASE).employee_range is None
    assert JobPosting(**BASE, employee_range="51-200").employee_range == "51-200"
