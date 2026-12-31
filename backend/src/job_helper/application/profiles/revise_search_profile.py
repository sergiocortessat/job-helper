"""Use case: save an edited search profile."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

from job_helper.application.ports import SearchProfileStore
from job_helper.application.profiles.profile_content import (
    SavedSearchProfile,
    SearchProfileContent,
    to_saved_search_profile,
    to_search_profile,
)
from job_helper.domain.profiles.rules import check_search_profile
from job_helper.shared.errors import SearchProfileChangedError, SearchProfileNotFoundError


def revise_search_profile(
    store: SearchProfileStore,
    *,
    profile_id: UUID,
    version: int,
    name: str,
    content: SearchProfileContent,
    now: Callable[[], datetime],
) -> SavedSearchProfile:
    """Replace the profile with the edited one, keeping its id and creation date.

    `version` is the one the person was looking at. The store compares it again when it
    writes, so of two edits at the same time only one is saved.
    """
    saved = store.load(profile_id)
    if saved is None:
        raise SearchProfileNotFoundError()
    if saved.version != version:
        raise SearchProfileChangedError()
    revised = check_search_profile(
        to_search_profile(
            content,
            profile_id=saved.id,
            name=name,
            version=version + 1,
            created_at=saved.created_at,
            updated_at=now(),
        )
    )
    if not store.replace(revised, expected_version=version):
        raise SearchProfileChangedError()
    return to_saved_search_profile(revised)
