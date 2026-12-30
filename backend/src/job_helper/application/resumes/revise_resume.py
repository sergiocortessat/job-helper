"""Use case: save an edited CV."""

from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from uuid import UUID

from job_helper.application.ports import ResumeStore
from job_helper.application.resumes.resume_content import (
    ResumeContent,
    SavedResume,
    to_master,
    to_saved_resume,
)
from job_helper.domain.resumes.items import accept_revision
from job_helper.shared.errors import ResumeChangedError, ResumeNotFoundError


def revise_resume(
    store: ResumeStore,
    *,
    resume_id: UUID,
    version: int,
    name: str,
    content: ResumeContent,
    item_id: Callable[[str], str],
    now: Callable[[], datetime],
) -> SavedResume:
    """Replace the CV with the edited one, keeping the id of every item that is still there.

    `version` is the one the person was looking at. The store compares it again when it
    writes, so of two edits at the same time only one is saved.
    """
    saved = store.load(resume_id)
    if saved is None:
        raise ResumeNotFoundError()
    if saved.version != version:
        raise ResumeChangedError()
    revised = replace(
        saved,
        name=name,
        content=accept_revision(to_master(content), saved.content, item_id),
        version=version + 1,
        updated_at=now(),
    )
    if not store.replace(revised, expected_version=version):
        raise ResumeChangedError()
    return to_saved_resume(revised)
