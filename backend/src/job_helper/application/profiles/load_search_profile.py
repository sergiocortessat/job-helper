"""Use case: read a saved search profile."""

from uuid import UUID

from job_helper.application.ports import SearchProfileStore
from job_helper.application.profiles.profile_content import (
    SavedSearchProfile,
    to_saved_search_profile,
)
from job_helper.shared.errors import SearchProfileNotFoundError


def load_search_profile(store: SearchProfileStore, profile_id: UUID) -> SavedSearchProfile:
    """Return the profile, or raise `SearchProfileNotFoundError`."""
    profile = store.load(profile_id)
    if profile is None:
        raise SearchProfileNotFoundError()
    return to_saved_search_profile(profile)
