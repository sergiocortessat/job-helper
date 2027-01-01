"""Use case: list the saved search profiles."""

from job_helper.application.ports import SearchProfileStore
from job_helper.application.profiles.profile_content import SearchProfileSummary


def list_search_profiles(store: SearchProfileStore) -> list[SearchProfileSummary]:
    """Return the saved profiles by name, without their content."""
    return [
        SearchProfileSummary(p.id, p.name, p.version, p.updated_at, p.resume_id)
        for p in store.list()
    ]
