"""Use case: delete a saved CV."""

from uuid import UUID

from job_helper.application.ports import ResumeStore
from job_helper.shared.errors import ResumeChangedError, ResumeNotFoundError


def delete_resume(store: ResumeStore, *, resume_id: UUID, version: int) -> None:
    """Delete the CV for good.

    `version` is the one the person was looking at. The store compares it again when it
    deletes, so a CV edited at the same time stays.

    A CV that a search profile uses is not deleted: the store raises `ResumeInUseError`.
    """
    saved = store.load(resume_id)
    if saved is None:
        raise ResumeNotFoundError()
    if saved.version != version:
        raise ResumeChangedError()
    if not store.delete(resume_id, expected_version=version):
        # It changed or disappeared after it was read: look again to say which.
        if store.load(resume_id) is None:
            raise ResumeNotFoundError()
        raise ResumeChangedError()
