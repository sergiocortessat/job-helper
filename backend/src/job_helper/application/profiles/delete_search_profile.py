"""Use case: delete a saved search profile."""

from uuid import UUID

from job_helper.application.ports import SearchProfileStore
from job_helper.shared.errors import SearchProfileChangedError, SearchProfileNotFoundError


def delete_search_profile(store: SearchProfileStore, *, profile_id: UUID, version: int) -> None:
    """Delete the search profile for good.

    `version` is the one the person was looking at. The store compares it again when it
    deletes, so a search profile edited at the same time stays.
    """
    saved = store.load(profile_id)
    if saved is None:
        raise SearchProfileNotFoundError()
    if saved.version != version:
        raise SearchProfileChangedError()
    if not store.delete(profile_id, expected_version=version):
        # It changed or disappeared after it was read: look again to say which.
        if store.load(profile_id) is None:
            raise SearchProfileNotFoundError()
        raise SearchProfileChangedError()
