"""Use case: read a search."""

from uuid import UUID

from job_helper.application.ports import SearchRunStore
from job_helper.application.search.search_content import SearchContent, to_search_content
from job_helper.shared.errors import SearchNotFoundError


def load_search(runs: SearchRunStore, search_id: UUID) -> SearchContent:
    """Return the search, or raise `SearchNotFoundError`."""
    run = runs.load(search_id)
    if run is None:
        raise SearchNotFoundError()
    return to_search_content(run)
