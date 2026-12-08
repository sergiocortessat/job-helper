from job_helper.shared.linkedin_urls import linkedin_job_url


def test_linkedin_job_url():
    assert linkedin_job_url("4012345678") == "https://www.linkedin.com/jobs/view/4012345678/"
