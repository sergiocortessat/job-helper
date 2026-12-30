"""Use case: list the saved CVs."""

from job_helper.application.ports import ResumeStore
from job_helper.application.resumes.resume_content import ResumeSummary


def list_resumes(store: ResumeStore) -> list[ResumeSummary]:
    """Return the saved CVs by name, without their content."""
    return [ResumeSummary(r.id, r.name, r.version, r.updated_at) for r in store.list()]
