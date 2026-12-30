"""Use case: save a new CV."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from job_helper.application.ports import ResumeStore
from job_helper.application.resumes.resume_content import (
    ResumeContent,
    SavedResume,
    to_master,
    to_saved_resume,
)
from job_helper.domain.resumes.items import accept_new
from job_helper.domain.resumes.resume import Resume


def save_resume(
    store: ResumeStore,
    *,
    name: str,
    content: ResumeContent,
    resume_id: Callable[[], UUID],
    item_id: Callable[[str], str],
    now: Callable[[], datetime],
) -> SavedResume:
    """Save the CV the person reviewed. The ids it has now are the ones it keeps."""
    accepted = accept_new(to_master(content), item_id)
    moment = now()
    resume = Resume(resume_id(), name, accepted, 1, moment, moment)
    store.add(resume)
    return to_saved_resume(resume)
