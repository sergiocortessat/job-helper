"""Use case: read a CV file and show its fields, without saving anything."""

from job_helper.application.resumes.resume_content import ResumeContent, from_master
from job_helper.domain.documents.master import parse_master
from job_helper.domain.resumes.items import without_empty_sections
from job_helper.shared.errors import InvalidResumeFileError

MAX_FILE_BYTES = 1_000_000


def preview_resume_import(data: bytes) -> ResumeContent:
    """Read the markdown format of the master CV. The person reviews the result and saves it."""
    if len(data) > MAX_FILE_BYTES:
        raise InvalidResumeFileError("it is larger than 1 MB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise InvalidResumeFileError("it is not a UTF-8 text file") from error
    try:
        master = without_empty_sections(parse_master(text))
    except ValueError as error:
        raise InvalidResumeFileError("two items have the same id") from error
    if not (master.sections or master.projects or master.roles):
        raise InvalidResumeFileError("no sections, projects or jobs were found")
    return from_master(master)
