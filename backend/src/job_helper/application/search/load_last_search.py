"""Use case: read the last search of a search profile."""

from uuid import UUID

from job_helper.application.ports import SearchProfileStore, SearchRunStore
from job_helper.application.search.search_content import SearchContent, to_search_content
from job_helper.shared.errors import SearchNotFoundError, SearchProfileNotFoundError


def load_last_search(
    profiles: SearchProfileStore, runs: SearchRunStore, *, profile_id: UUID
) -> SearchContent:
    """Return the search of the profile that started last.

    Raise `SearchProfileNotFoundError` if there is no such profile, and `SearchNotFoundError`
    if it was never searched.
    """
    if profiles.load(profile_id) is None:
        raise SearchProfileNotFoundError()
    run = runs.load_last(profile_id)
    if run is None:
        raise SearchNotFoundError()
    return to_search_content(run)
