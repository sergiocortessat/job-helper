"""Use case: save a new search profile."""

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


def save_search_profile(
    store: SearchProfileStore,
    *,
    name: str,
    content: SearchProfileContent,
    profile_id: Callable[[], UUID],
    now: Callable[[], datetime],
) -> SavedSearchProfile:
    """Check the profile and save it as version 1."""
    moment = now()
    profile = check_search_profile(
        to_search_profile(
            content,
            profile_id=profile_id(),
            name=name,
            version=1,
            created_at=moment,
            updated_at=moment,
        )
    )
    store.add(profile)
    return to_saved_search_profile(profile)
