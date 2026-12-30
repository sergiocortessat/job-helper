"""Use case: read a saved CV."""

from uuid import UUID

from job_helper.application.ports import ResumeStore
from job_helper.application.resumes.resume_content import SavedResume, to_saved_resume
from job_helper.shared.errors import ResumeNotFoundError


def load_resume(store: ResumeStore, resume_id: UUID) -> SavedResume:
    """Return the CV with its content, or raise `ResumeNotFoundError`."""
    resume = store.load(resume_id)
    if resume is None:
        raise ResumeNotFoundError()
    return to_saved_resume(resume)
