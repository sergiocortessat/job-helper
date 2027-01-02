"""The use cases the routes can call, already connected by `bootstrap.py`."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from job_helper.application.offers.mark_offers import MarkedOffers
from job_helper.application.offers.offer_content import ProfileOffers, SavedOffer
from job_helper.application.profiles.profile_content import (
    SavedSearchProfile,
    SearchProfileSummary,
)
from job_helper.application.resumes.resume_content import (
    ResumeContent,
    ResumeSummary,
    SavedResume,
)
from job_helper.application.search.search_content import SearchContent


@dataclass(frozen=True)
class ResumeServices:
    """Use cases of the CV."""

    preview_import: Callable[[bytes], ResumeContent]
    save: Callable[..., SavedResume]
    list: Callable[[], list[ResumeSummary]]
    load: Callable[[UUID], SavedResume]
    revise: Callable[..., SavedResume]
    delete: Callable[..., None]


@dataclass(frozen=True)
class ProfileServices:
    """Use cases of the search profiles."""

    save: Callable[..., SavedSearchProfile]
    list: Callable[[], list[SearchProfileSummary]]
    load: Callable[[UUID], SavedSearchProfile]
    revise: Callable[..., SavedSearchProfile]
    delete: Callable[..., None]


@dataclass(frozen=True)
class OfferServices:
    """Use cases of the offers."""

    list: Callable[..., ProfileOffers]
    load: Callable[..., SavedOffer]
    mark: Callable[..., SavedOffer]
    mark_many: Callable[..., MarkedOffers]


@dataclass(frozen=True)
class SearchServices:
    """Use cases of the searches, and what the API does with them when it starts and closes."""

    start: Callable[..., SearchContent]
    load: Callable[[UUID], SearchContent]
    load_last: Callable[..., SearchContent]
    interrupt_unfinished: Callable[[], None]
    close: Callable[[], None]


@dataclass(frozen=True)
class ApiServices:
    """One callable per use case."""

    check_health: Callable[[], None]
    resumes: ResumeServices
    profiles: ProfileServices
    offers: OfferServices
    # Without it there is nothing to do when the API starts or closes.
    searches: SearchServices | None = None


def _get_services(request: Request) -> ApiServices:
    return request.app.state.services


Services = Annotated[ApiServices, Depends(_get_services)]
