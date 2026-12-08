import pytest

from job_helper.presentation.job_ref import parse_job_ref
from job_helper.shared.errors import InvalidJobRefError


@pytest.mark.parametrize(
    "ref",
    [
        "4012345678",
        "https://www.linkedin.com/jobs/view/4012345678/",
        "https://www.linkedin.com/jobs/view/4012345678",
        "https://www.linkedin.com/jobs/view/4012345678/?trackingId=abc",
        "https://www.linkedin.com/jobs/view/backend-engineer-at-acme-4012345678/",
        "https://es.linkedin.com/jobs/view/4012345678/",
        "https://www.linkedin.com/jobs/collections/recommended/?currentJobId=4012345678",
        "https://www.linkedin.com/jobs/search/?keywords=python&currentJobId=4012345678&x=1",
        "www.linkedin.com/jobs/view/4012345678/",
    ],
)
def test_parse_job_ref_valid(ref):
    assert parse_job_ref(ref) == "4012345678"


@pytest.mark.parametrize(
    "ref",
    [
        "",
        " ",
        "abc",
        "12a45",
        " 4012345678",
        "4012345678 ",
        "-5",
        "https://www.linkedin.com/jobs/",
        "https://www.linkedin.com/jobs/view/",
        "https://www.linkedin.com/jobs/search/?currentJobId=abc",
        "https://www.linkedin.com/in/someone/",
        "https://example.com/jobs/view/4012345678/",
        "https://notlinkedin.com/jobs/view/4012345678/",
        "https://www.linkedin.com.evil.com/jobs/view/4012345678/",
    ],
)
def test_parse_job_ref_invalid(ref):
    with pytest.raises(InvalidJobRefError) as info:
        parse_job_ref(ref)

    assert info.value.code == "INVALID_JOB_REF"
    assert info.value.ref == ref
